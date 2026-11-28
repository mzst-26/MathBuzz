#regression tests from the 22 Nov audit of the tool runner and the tool service
import asyncio
import threading
import unittest
from unittest import mock

from test_tools_runner import RunnerCase
import test_tools_service as serviceTests


class TestFastFailures(RunnerCase):

    async def testStoreCrashFailsTheJobInsteadOfRaising(self):
        with mock.patch.object(self.store, "save", side_effect=OSError("disk full")):
            job = await self.submit({"shape": "circle"})
        self.assertEqual(job["status"], "failed")
        self.assertIn("failed unexpectedly", job["error"])

    async def testStoreSaveRunsOffTheEventLoop(self):
        seen = []
        realSave = self.store.save

        #record the thread the store runs on, then save for real
        def recordingSave(*args):
            seen.append(threading.current_thread() is threading.main_thread())
            return realSave(*args)

        with mock.patch.object(self.store, "save", side_effect=recordingSave):
            job = await self.submit({"shape": "square"})
        self.assertEqual(job["status"], "done", job.get("error"))
        self.assertEqual(seen, [False])


class TestCheckCrash(RunnerCase):

    async def testCrashingCheckIsARefusal(self):
        module = self.registry.runModule("fakedraw")
        with mock.patch.object(module, "check", side_effect=KeyError("shape"), create=True):
            job = await self.submit({"shape": "circle"})
        self.assertEqual(job["status"], "rejected")
        self.assertEqual(job["httpStatus"], 500)


class TestMediumFailures(RunnerCase):
    cost = "medium"

    async def testCrashedMediumJobEndsFailedNotRunning(self):
        with mock.patch.object(self.store, "save", side_effect=OSError("disk full")):
            job = await self.submit({"shape": "circle"}, wait=False)
            done = await self.runner.waitJob(job["id"], 10)
        self.assertEqual(done["status"], "failed")
        self.assertIsNotNone(done["finishedAt"])


class TestServiceRecovery(unittest.IsolatedAsyncioTestCase):
    #the same tool service setup as the service tests, without running their tests again
    asyncSetUp = serviceTests.TestToolService.asyncSetUp
    asyncTearDown = serviceTests.TestToolService.asyncTearDown

    async def testFailedDetectIsTriedAgain(self):
        realDetect = self.service.registry.detect
        calls = []

        #fail the first check only
        async def flakyDetect(refresh=False):
            calls.append(refresh)
            if len(calls) == 1:
                raise RuntimeError("detect broke")
            return await realDetect(refresh=refresh)

        with mock.patch.object(self.service.registry, "detect", side_effect=flakyDetect):
            with self.assertRaises(RuntimeError):
                await self.service.ensureDetected()
            await self.service.ensureDetected()
        self.assertTrue(self.service.detected)
        self.assertEqual(len(calls), 2)

    async def testMakeVisualDoesNotWaitForSlowJobs(self):
        plan = {"tool": "fakedraw", "action": "draw", "template": "shapeCard", "params": {"shape": "circle"}}
        queued = {"id": "j1", "status": "queued", "cost": "slow"}
        suggest = mock.AsyncMock(return_value={"pick": {"tool": "fakedraw"}, "plan": plan})
        run = mock.AsyncMock(return_value=queued)
        waiter = mock.AsyncMock(side_effect=AssertionError("must not wait"))
        with mock.patch.object(self.service, "suggest", suggest):
            with mock.patch.object(self.service, "run", run):
                with mock.patch.object(self.service, "waitJob", waiter):
                    block = await asyncio.wait_for(self.service.makeVisual("draw a circle shape"), 2)
        self.assertIsNone(block)
        waiter.assert_not_called()


if __name__ == "__main__":
    unittest.main()
