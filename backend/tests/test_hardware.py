import unittest
from unittest import mock

from learnanything.mathbuzz import guard, hardware


class ParseTests(unittest.TestCase):
    def test_nvidia(self):
        self.assertEqual(hardware.parseNvidia("NVIDIA GeForce RTX 4090, 24564 MiB\n"), ("NVIDIA GeForce RTX 4090", 24.0))
        self.assertIsNone(hardware.parseNvidia(""))

    def test_amd(self):
        self.assertEqual(hardware.parseAmd("Card series:  Radeon RX 7900 XTX\n"), "Radeon RX 7900 XTX")
        self.assertEqual(hardware.parseAmd("  Marketing Name:  AMD Ryzen 9\n  Marketing Name: Radeon PRO W7800\n"),
                         "Radeon PRO W7800")

    def test_vulkan_skips_software(self):
        out = "deviceName = llvmpipe (LLVM 15)\ndeviceName = Intel(R) Arc(TM) A770\n"
        self.assertEqual(hardware.parseVulkan(out), "Intel(R) Arc(TM) A770")


class DetectTests(unittest.TestCase):
    def detect(self, system, machine, outputs):
        def fake(cmd, timeout=3):
            return outputs.get(cmd[0], "")
        with mock.patch.object(hardware.platform, "system", return_value=system), \
                mock.patch.object(hardware.platform, "machine", return_value=machine), \
                mock.patch.object(hardware, "run", side_effect=fake):
            return hardware.detectGpu(16.0)

    def test_apple_silicon(self):
        self.assertEqual(self.detect("Darwin", "arm64", {"sysctl": "Apple M1 Max\n"}), ("metal", "Apple M1 Max", 16.0))

    def test_nvidia(self):
        self.assertEqual(self.detect("Linux", "x86_64", {"nvidia-smi": "RTX 3060, 12288 MiB\n"}), ("cuda", "RTX 3060", 12.0))

    def test_none(self):
        self.assertEqual(self.detect("Linux", "x86_64", {}), ("none", "", 0))

    def test_run_never_raises(self):
        with mock.patch.object(hardware.shutil, "which", return_value="/x"), \
                mock.patch.object(hardware.subprocess, "run", side_effect=OSError):
            self.assertEqual(hardware.run(["nvidia-smi"]), "")

    def test_ollama_ps(self):
        class R:
            def json(self):
                return {"models": [{"name": "m", "size": 200 * 2**20, "size_vram": 100 * 2**20}]}
        with mock.patch.object(hardware.httpx, "get", return_value=R()):
            self.assertEqual(hardware.ollamaPs()[0]["gpuPercent"], 50)
        with mock.patch.object(hardware.httpx, "get", side_effect=OSError):
            self.assertEqual(hardware.ollamaPs(), [])


class OptionsTests(unittest.TestCase):
    def test_gpu_and_cpu(self):
        gpu = {"gpu": "metal", "cpuCores": 8}
        with mock.patch.object(hardware, "detect", return_value=gpu):
            opts = guard.modelOptions()
        self.assertEqual((opts["num_gpu"], opts["num_thread"]), (999, 7))
        with mock.patch.object(hardware, "detect", return_value={"gpu": "none", "cpuCores": 8}), \
                mock.patch.object(guard.os, "cpu_count", return_value=8):
            opts = guard.modelOptions()
        self.assertNotIn("num_gpu", opts)
        self.assertEqual(opts["num_thread"], 4)
        with mock.patch.object(hardware, "detect", return_value={"gpu": "cuda", "cpuCores": 1}):
            self.assertEqual(guard.modelOptions()["num_thread"], 1)

    def test_num_ctx_is_the_shared_context(self):
        with mock.patch.object(hardware, "detect", return_value={"gpu": "none", "cpuCores": 4}):
            self.assertEqual(guard.modelOptions()["num_ctx"], guard.sharedCtx())


#the tutor and every other Ollama call carry the GPU offload options when a GPU is found
def test_provider_options_offload_to_gpu():
    from unittest import mock
    from learnanything.ai import providers
    with mock.patch("learnanything.mathbuzz.guard.modelOptions", return_value={"num_gpu": 999, "num_thread": 9, "num_ctx": 1024}):
        out = providers.computeOptions()
    assert out == {"num_gpu": 999, "num_thread": 9}
