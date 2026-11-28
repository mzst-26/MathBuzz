#tests of the distillation steps train, export and evaluate with a fake trainer and a fake converter
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from distilltesting import fakeGenerate
from distilltesting import makeConfig
from distilltesting import root
from distilltesting import writeTrain
import common
import evaluate
import export
import filter as filterStep
import generate
import peftTrain
import replyChecks
import teacher
import train
from learnanything.ai.providers import ChatMessage


#the engine picked in a test
def pickMlx():
    return "mlx"


#the engine picked in a test on a machine that is not a mac
def pickPeft():
    return "peft"


class TestTrain(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path, self.config = makeConfig(self.tmp.name)
        writeTrain(self.config, "tutor", 40)

    def tearDown(self):
        self.tmp.cleanup()

    def testMlxCommandAndConfig(self):
        calls = []
        code = train.main(["--config", self.path, "--roles", "tutor"], recorder=calls, detect=pickMlx)
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][1:3], ["-m", "mlx_lm.lora"])
        yaml = (Path(self.config["paths"]["work"]) / "tutor" / "mlx.yaml").read_text()
        self.assertIn("model: \"Qwen/Qwen2.5-0.5B-Instruct\"", yaml)
        self.assertIn("iters: 40", yaml)
        self.assertIn("lora_parameters:\n  rank: 16", yaml)
        self.assertIn("mask_prompt: true", yaml)
        self.assertNotIn("resume_adapter_file", yaml)

    def testPeftCommandWhenNotOnAMac(self):
        calls = []
        train.main(["--config", self.path, "--roles", "tutor"], recorder=calls, detect=pickPeft)
        self.assertTrue(calls[0][1].endswith("peftTrain.py"))
        saved = json.loads((Path(self.config["paths"]["work"]) / "tutor" / "peft.json").read_text())
        self.assertEqual(saved["rank"], 16)
        self.assertEqual(saved["maxSeqLength"], 2048)

    def testResumeFromCheckpoint(self):
        adapters = Path(self.config["paths"]["work"]) / "tutor" / "adapters"
        adapters.mkdir(parents=True)
        (adapters / "adapters.safetensors").write_text("x")
        (adapters / "0000015_adapters.safetensors").write_text("x")
        calls = []
        train.main(["--config", self.path, "--roles", "tutor", "--engine", "mlx"], recorder=calls)
        yaml = (adapters.parent / "mlx.yaml").read_text()
        self.assertIn("resume_adapter_file", yaml)
        self.assertIn("iters: 25", yaml)
        fresh = []
        train.main(["--config", self.path, "--roles", "tutor", "--engine", "mlx", "--fresh"], recorder=fresh)
        self.assertNotIn("resume_adapter_file", (adapters.parent / "mlx.yaml").read_text())

    def testFinishedRoleIsSkipped(self):
        calls = []
        train.main(["--config", self.path, "--roles", "tutor", "--engine", "mlx"], recorder=calls)
        again = []
        train.main(["--config", self.path, "--roles", "tutor", "--engine", "mlx"], recorder=again)
        self.assertEqual(len(calls), 1)
        self.assertEqual(again, [])

    def testDryRunRunsAndWritesNothing(self):
        calls = []
        train.main(["--config", self.path, "--roles", "tutor", "--engine", "mlx", "--dryRun"], recorder=calls)
        self.assertEqual(calls, [])
        self.assertFalse(Path(self.config["paths"]["work"]).exists())

    def testMissingDataIsReported(self):
        calls = []
        code = train.main(["--config", self.path, "--roles", "section", "--engine", "mlx"], recorder=calls)
        self.assertEqual(code, 0)
        self.assertEqual(calls, [])

    def testEngineDetectionAndSteps(self):
        self.assertIn(train.detectEngine(), ("mlx", "peft"))
        self.assertEqual(train.stepsFor(100, 2, 2), 100)
        self.assertEqual(train.stepsFor(1, 1, 8), 1)
        self.assertEqual(train.minutesFor(72000, 2, 1200), 2.0)


class TestExport(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path, self.config = makeConfig(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def testCommandsInOrder(self):
        calls = []
        code = export.main(["--config", self.path, "--roles", "section"], recorder=calls)
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][1:3], ["-m", "mlx_lm.fuse"])
        self.assertTrue(calls[1][1].endswith("convert_hf_to_gguf.py"))
        self.assertEqual(calls[2][0], "llama-quantize")
        self.assertEqual(calls[2][3], "Q4_K_M")
        self.assertEqual(calls[3][3], "Q8_0")
        self.assertEqual(len(calls), 4)

    def testOllamaCreateOnlyWhenAsked(self):
        calls = []
        export.main(["--config", self.path, "--roles", "tutor", "--create"], recorder=calls)
        self.assertEqual(calls[-1][:3], ["ollama", "create", "learnanything-tiny-tutor"])
        modelfile = Path(self.config["paths"]["work"]) / "tutor" / "Modelfile"
        text = modelfile.read_text()
        self.assertIn("FROM ./gguf/learnanything-tiny-tutor-Q4_K_M.gguf", text)
        self.assertIn("<|im_start|>", text)
        self.assertIn('PARAMETER stop "<|im_end|>"', text)

    def testDryRunRunsNothing(self):
        calls = []
        export.main(["--config", self.path, "--dryRun", "--create"], recorder=calls)
        self.assertEqual(calls, [])
        self.assertFalse(Path(self.config["paths"]["work"]).exists())

    def testMissingAdapterIsReported(self):
        code = export.main(["--config", self.path, "--roles", "tutor"])
        self.assertEqual(code, 0)

    def testPeftTrainedRoleIsMergedWithPeft(self):
        state = Path(self.config["paths"]["work"]) / "tutor"
        state.mkdir(parents=True)
        (state / "train_state.json").write_text(json.dumps({"done": True, "engine": "peft"}))
        calls = []
        export.main(["--config", self.path, "--roles", "tutor"], recorder=calls)
        self.assertTrue(calls[0][1].endswith("peftMerge.py"))

    def testDiskEstimate(self):
        self.assertTrue(1.0 < export.diskGb(self.config) < 10.0)

    def testPeftScriptsCompile(self):
        for name in ("peftTrain.py", "peftMerge.py"):
            source = (root / "distill" / name).read_text()
            self.assertTrue(replyChecks.compiles(source))


class TestPeftEncoding(unittest.TestCase):

    def testOnlyTheAnswerIsLearned(self):
        #a tiny tokenizer stand in, one token per character
        class Tok:
            #rule 0: peftTrain calls the tokenizer by its library name
            #rule 0: peftTrain calls the tokenizer by its library name
            def apply_chat_template(self, messages, tokenize=True, add_generation_prompt=False):
                text = ""
                for m in messages:
                    text += m["content"]
                if add_generation_prompt:
                    text += ">"
                return list(range(len(text)))

        messages = [{"role": "user", "content": "abc"}, {"role": "assistant", "content": "xy"}]
        row = peftTrain.encode(Tok(), messages, 100)
        self.assertEqual(row["labels"][:4], [-100, -100, -100, -100])
        self.assertEqual(len(row["input_ids"]), 5)
        self.assertEqual(peftTrain.encode(Tok(), messages, 3)["input_ids"], [0, 1, 2])


class FakeOllama(BaseHTTPRequestHandler):

    #rule 0: the http server calls log_message to print each request
    def log_message(self, *args):
        return

    #rule 0: the http server names its handlers do_GET and do_POST
    def do_GET(self):
        self.reply([{"models": [{"name": "m"}]}])

    #rule 0: see do_GET
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        messages = []
        for m in body["messages"]:
            messages.append(ChatMessage(m["role"], m["content"]))
        text = self.server.fake.ask(messages, body.get("format"), 100)
        self.reply([{"message": {"content": text}, "done": False}, {"done": True, "eval_count": 10,
                                                                      "eval_duration": 1000000000}])

    def reply(self, chunks):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for chunk in chunks:
            self.wfile.write((json.dumps(chunk) + "\n").encode("utf-8"))


class TestHttpPipeline(unittest.TestCase):

    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), FakeOllama)
        self.server.fake = teacher.FakeTeacher()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.tmp = tempfile.TemporaryDirectory()
        self.path, self.config = makeConfig(self.tmp.name)
        self.config["teacher"]["url"] = self.url
        Path(self.path).write_text(json.dumps(self.config))

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def testGenerateThroughOllamaHttpThenFilter(self):
        self.assertEqual(generate.main(["--config", self.path, "--limit", "3"]), 0)
        data = Path(self.config["paths"]["data"])
        self.assertTrue(common.readJsonl(data / "raw" / "tutor.jsonl"))
        self.assertEqual(filterStep.main(["--config", self.path]), 0)
        self.assertTrue((data / "outline" / "train.jsonl").exists())

    def testEvaluateWithFakeModels(self):
        generate.main(["--config", self.path, "--fake", "--limit", "6"])
        filterStep.main(["--config", self.path])
        benchCalls = []

        def fakeBench(argv):
            benchCalls.append(argv)
            out = Path(argv[argv.index("--out") + 1])
            out.mkdir(parents=True, exist_ok=True)
            rows = [{"model": "m", "role": "tutor", "runs": 1, "errors": 0, "quality": 0.5, "judge": None,
                     "ttft": 0.1, "tps": 10.0, "memoryGb": 1.0}]
            (out / "2026-11-22.json").write_text(json.dumps({"rows": rows}))
            return 0

        def fakeChat(url, model, messages, schema=None, think=False, numPredict=700, temperature=0.2):
            return {"text": "not json", "error": "", "tps": 12.0}

        def fakeList(url):
            return ["learnanything-tiny-tutor", "qwen2.5:0.5b", "qwen2.5:14b"]

        code = evaluate.main(["--config", self.path, "--roles", "tutor,section", "--heldOut", "2"], chat=fakeChat,
                             lister=fakeList, bench=fakeBench)
        self.assertEqual(code, 0)
        reports = list((Path(self.config["paths"]["reports"])).glob("*/report.md"))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text()
        self.assertIn("Held out pass rate", text)
        self.assertIn("learnanything-tiny-tutor", text)
        self.assertEqual(len(benchCalls), 2)
        self.assertIn("--noThink", benchCalls[0])

    def testHeldOutTargetsScoreAsPasses(self):
        generate.main(["--config", self.path, "--fake", "--limit", "8"])
        filterStep.main(["--config", self.path, "--roles", "tutor"])
        folder = Path(self.config["paths"]["data"]) / "tutor"
        rows = common.readJsonl(folder / "valid.jsonl")
        metas = common.readJsonl(folder / "valid.meta.jsonl")
        self.assertTrue(rows)

        def echoChat(url, model, messages, schema=None, think=False, numPredict=700, temperature=0.2):
            return {"text": rows[0]["messages"][-1]["content"], "error": "", "tps": 5.0}

        result = evaluate.heldOutRate("tutor", "student", "m", rows[:1], metas[:1], self.config, echoChat)
        self.assertEqual(result["passed"], 1)
        self.assertEqual(result["total"], 1)

    def testEvaluateDryRun(self):
        code = evaluate.main(["--config", self.path, "--dryRun"])
        self.assertEqual(code, 0)
        self.assertFalse(Path(self.config["paths"]["reports"]).exists())


if __name__ == "__main__":
    unittest.main()
