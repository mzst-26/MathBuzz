#background jobs without redis, a jobs table for state and one asyncio worker in the app
import asyncio
import logging
import traceback

from .ids import newId
from .ids import now

log = logging.getLogger("learnanything.jobs")


#what a running job uses to report progress and to see if it was cancelled
class JobHandle:

    def __init__(self, db, jobId):
        self.db = db
        self.id = jobId

    #store how far the job is, fraction goes from 0 to 1
    def progress(self, fraction, message=""):
        fraction = max(0.0, min(1.0, fraction))
        sql = "UPDATE jobs SET progress=?, message=?, updated_at=? WHERE id=?"
        self.db.execute(sql, (fraction, message[:300], now(), self.id))

    #true when the student cancelled the job
    def cancelled(self):
        row = self.db.one("SELECT status FROM jobs WHERE id=?", (self.id,))
        if row is None:
            return False
        return row["status"] == "cancelled"


#runs queued jobs one at a time and side tasks next to them
class JobRunner:

    def __init__(self, db):
        self.db = db
        self.queue = asyncio.Queue()
        self.worker = None
        self.side = set()

    #jobs left from a previous run are marked failed, then the worker starts
    def start(self):
        sql = ("UPDATE jobs SET status='failed', error='Interrupted when the app stopped', updated_at=? "
               "WHERE status IN ('queued','running')")
        self.db.execute(sql, (now(),))
        self.worker = asyncio.create_task(self.run())

    #cancel the worker and the side tasks
    async def stop(self):
        tasks = [self.worker]
        tasks.extend(self.side)
        for task in tasks:
            if task:
                task.cancel()

    #add a job to the queue and return its id, fn gets a JobHandle
    def addJob(self, kind, fn, spaceId=None, refId=None, message="Waiting…"):
        jobId = newId()
        sql = ("INSERT INTO jobs(id, kind, space_id, ref_id, status, message, created_at, updated_at) "
               "VALUES (?,?,?,?, 'queued', ?, ?, ?)")
        self.db.execute(sql, (jobId, kind, spaceId, refId, message, now(), now()))
        self.queue.put_nowait((jobId, fn))
        return jobId

    #start a side task, its errors are logged and never raised
    def spawn(self, coro):
        task = asyncio.create_task(self.guarded(coro))
        self.side.add(task)
        task.add_done_callback(self.side.discard)

    #run one side task and log a failure
    async def guarded(self, coro):
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("background task failed")

    #wait until queued jobs and side tasks finish, used by tests
    async def drain(self):
        await self.queue.join()
        while self.side:
            await asyncio.gather(*list(self.side), return_exceptions=True)
            #let the done callbacks remove finished tasks, a gather of done tasks does not yield
            await asyncio.sleep(0)

    #the worker loop
    async def run(self):
        while True:
            jobId, fn = await self.queue.get()
            try:
                await self.runOne(jobId, fn)
            finally:
                self.queue.task_done()

    #run one job and store how it ended, a failed job never stops the worker
    async def runOne(self, jobId, fn):
        try:
            row = self.db.one("SELECT status FROM jobs WHERE id=?", (jobId,))
            if row and row["status"] == "cancelled":
                return
            sql = "UPDATE jobs SET status='running', updated_at=? WHERE id=? AND status='queued'"
            self.db.execute(sql, (now(), jobId))
            await fn(JobHandle(self.db, jobId))
            sql = "UPDATE jobs SET status='done', progress=1, updated_at=? WHERE id=? AND status='running'"
            self.db.execute(sql, (now(), jobId))
        except asyncio.CancelledError:
            raise
        except Exception as error:
            log.error("job %s failed: %s", jobId, traceback.format_exc())
            text = str(error)[:500] or error.__class__.__name__
            sql = "UPDATE jobs SET status='failed', error=?, updated_at=? WHERE id=? AND status != 'cancelled'"
            self.db.execute(sql, (text, now(), jobId))
