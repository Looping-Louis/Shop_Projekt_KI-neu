"""Tests für systeminfo.py mit nachgestellten Systemausgaben. Kein Rechner aus dem Projekt ist dafür nötig."""

import json
import unittest
from unittest.mock import patch

import agent_llm
import systeminfo
from agent_llm import LlmSettings

GIB = systeminfo.GIB
LOCAL = "http://127.0.0.1:11434/v1"
MAC = {
    ("sysctl", "machdep.cpu.brand_string"): "Apple M4", ("sysctl", "hw.physicalcpu"): "10",
    ("sysctl", "hw.logicalcpu"): "10", ("sysctl", "hw.memsize"): str(24 * GIB),
    ("system_profiler", "-json"): json.dumps({"SPDisplaysDataType": [
        {"sppci_model": "Apple M4", "sppci_cores": "10", "spdisplays_ndrvs": [{"_spdisplays_display-serial-number": "GEHEIM"}]}]}),
    ("vm_stat", "vm_stat"): "Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free: 65536.\n"
                            "Pages active: 9.\nPages inactive: 65536.\nPages speculative: 0.",
    ("pmset", "batt"): "Now drawing from 'Battery Power'", ("pmset", "-g"): " lowpowermode 1"}
WINDOWS = {
    ("powershell", "query"): json.dumps({"cores": 12, "gpus": ["NVIDIA GeForce RTX 4080 SUPER", "AMD Radeon(TM) Graphics"]}),
    ("nvidia-smi", "query"): "NVIDIA GeForce RTX 4080 SUPER, 16376, 15000, 566.14",
    ("powercfg", "/getactivescheme"): "GUID des Energieschemas: 381b4222  (Ausbalanciert)"}
REGISTRY = ("AMD Ryzen 9 7900X3D 12-Core Processor            ",
            {"NVIDIA GeForce RTX 4080 SUPER": 16 * GIB, "AMD Radeon(TM) Graphics": GIB // 2, "Ausgebaute Karte": 8 * GIB})


def outputs(known: dict):
    def run(*command, timeout=10):
        name, last = command[0], command[-1]
        return known.get((name, last)) or known.get((name, "query" if name in ("powershell", "nvidia-smi") else "")) or ""
    return run


class SysteminfoTest(unittest.TestCase):
    def detect(self, system: str, known: dict, registry=(None, {}), memory=(None, None), machine="AMD64", url=LOCAL) -> dict:
        systeminfo._fixed.cache_clear()
        self.addCleanup(systeminfo._fixed.cache_clear)
        with (patch.object(systeminfo.platform, "system", return_value=system),
              patch.object(systeminfo.platform, "machine", return_value=machine),
              patch.object(systeminfo, "run_tool", outputs(known)), patch.object(systeminfo, "_read", return_value=""),
              patch.object(systeminfo, "_windows_registry", return_value=registry),
              patch.object(systeminfo, "_windows_memory", return_value=memory)):
            return systeminfo.hardware(url)

    def test_apple_silicon_shares_its_memory(self):
        data = self.detect("Darwin", MAC, machine="arm64")
        self.assertEqual((data["id"], data["cores"], data["ram_gb"], data["ram_free_gb"]), ("apple-m4-24gb", 10, 24, 2))
        self.assertTrue(data["unified_memory"])
        self.assertEqual(data["power"], "Akku, Stromsparmodus")
        self.assertIn("nutzt den Arbeitsspeicher mit", "\n".join(systeminfo.hardware_lines(data)))
        self.assertNotIn("GEHEIM", json.dumps(data))
        self.assertEqual(systeminfo.backend(data, {"gpu_percent": 100}), "Metal")

    def test_windows_with_dedicated_gpu(self):
        data = self.detect("Windows", WINDOWS, REGISTRY, (63.2 * GIB, 40 * GIB))
        self.assertEqual(data["id"], "amd-ryzen-9-7900x3d-rtx-4080-super-63gb")
        self.assertEqual((data["cores"], data["ram_free_gb"], data["vram_free_gb"]), (12, 40, 14.6))
        self.assertEqual([(item["name"], item["memory_gb"]) for item in data["gpus"]],
                         [("NVIDIA GeForce RTX 4080 SUPER", 16), ("AMD Radeon(TM) Graphics", 0.5)])
        self.assertEqual(systeminfo.backend(data, {"gpu_percent": 60}), "CUDA")
        self.assertEqual(systeminfo.backend(data, {"gpu_percent": 0}), "CPU")

    def test_computer_without_dedicated_gpu(self):
        known = {("powershell", "query"): json.dumps({"cores": 4, "gpus": ["Intel(R) UHD Graphics"]})}
        data = self.detect("Windows", known, ("Intel(R) Core(TM) i5-1135G7 @ 2.40GHz", {"Intel(R) UHD Graphics": None}),
                           (15.7 * GIB, 8 * GIB))
        self.assertEqual(data["id"], "intel-core-i5-1135g7-intel-uhd-16gb")
        self.assertIsNone(data["vram_free_gb"])
        self.assertIn("unbekannt Grafikspeicher", systeminfo.gpu_text(data))
        self.assertIsNone(systeminfo.backend(data, {"gpu_percent": 50}))

    def test_nothing_available_never_fails(self):
        for system in ("Darwin", "Windows", "Linux", "FreeBSD"):
            with self.subTest(system=system):
                data = self.detect(system, {})
                self.assertEqual((data["cpu"], data["ram_gb"], data["gpus"]), (None, None, []))
                self.assertIn("unbekannt", "\n".join(systeminfo.hardware_lines(data)))
        with patch.object(systeminfo, "_macos", side_effect=RuntimeError):
            self.assertIsNone(self.detect("Darwin", MAC)["cpu"])
        self.assertEqual(systeminfo.run_tool("dieser-befehl-existiert-nicht"), "")
        self.assertEqual(systeminfo.run_tool("python3", "-c", "import time; time.sleep(5)", timeout=0.1), "")

    def test_model_on_another_computer_is_not_mixed_up(self):
        for url, host in ((LOCAL, "dieser Rechner"), ("http://192.168.0.7:11434/v1", "anderer Rechner"),
                          ("https://api.openai.com/v1", "Anbieter")):
            self.assertEqual(systeminfo.model_host(url), host)
        data = self.detect("Darwin", MAC, machine="arm64", url="http://192.168.0.7:11434/v1")
        self.assertIsNone(systeminfo.backend(data, {"gpu_percent": 100}))
        self.assertIn("dessen Hardware ist unbekannt", "\n".join(systeminfo.hardware_lines(data)))
        self.assertNotIn("Apple", systeminfo.short_line(data, {"gpu_percent": 100}))

    def test_split_is_shown_like_ollama_ps(self):
        for size, vram, text in ((100, 100, "100 % GPU"), (100, 60, "40 % CPU / 60 % GPU"), (100, 0, "100 % CPU"),
                                 (100, None, "unbekannt"), (None, None, "unbekannt")):
            self.assertEqual(systeminfo.split_text(systeminfo.memory_split(size, vram)), text)

    def test_model_server_reports_the_loaded_model(self):
        answers = {"/api/version": {"version": "0.40.25"}, "/api/ps": {"models": [
            {"name": "m", "digest": "abcdef0123456789", "context_length": 16384, "size": 10 * GIB, "size_vram": 6 * GIB,
             "details": {"quantization_level": "Q4_K_M"}}]}}
        settings = LlmSettings(LOCAL, "m", 0, 7, None, 1)
        with patch.object(agent_llm, "ollama", lambda settings, path: answers[path]):
            server = agent_llm.model_server(settings)
            self.assertEqual(server, {"ollama": "0.40.25", "model_digest": "abcdef012345", "context_length": 16384,
                                      "quantization": "Q4_K_M", "memory": {"size_gb": 10, "vram_gb": 6, "gpu_percent": 60}})
            answers["/api/ps"] = {"models": []}
            self.assertIsNone(agent_llm.model_server(settings)["memory"])
        with patch.object(agent_llm, "ollama", side_effect=OSError):
            self.assertEqual(agent_llm.model_server(settings), {})


if __name__ == "__main__":
    unittest.main()
