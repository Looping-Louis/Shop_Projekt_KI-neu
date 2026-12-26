"""Auf welchem Rechner läuft der Agent, und wie verteilt sich das Sprachmodell dort auf CPU und GPU?

Nur Standardbibliothek und Bordmittel des Betriebssystems. Was sich nicht ermitteln lässt, ist None und erscheint als
"unbekannt". Keine Abfrage hält den Agenten auf oder lässt ihn scheitern. Erfasst werden weder Rechnername noch
Benutzer oder Seriennummern.

Die Verteilung ist eine Aussage über den Speicher: Welcher Anteil des Modells liegt im Speicher der GPU? Wie stark CPU
und GPU ausgelastet sind, misst dieses Modul nicht.
"""

import ctypes
import functools
import json
import os
import platform
import re
import subprocess
from urllib.parse import urlparse

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
THIS_COMPUTER, OTHER_COMPUTER, PROVIDER = "dieser Rechner", "anderer Rechner", "Anbieter"
GIB = 1024 ** 3


def run_tool(*command: str, timeout: float = 10) -> str:
    """Ausgabe eines Systembefehls, leer bei jedem Fehler."""
    try:
        return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read()
    except OSError:
        return ""


def _number(text: str | None) -> int | None:
    return int(text) if text and text.strip().isdigit() else None


def _json(text: str):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _gib(size: float | None, digits: int = 1) -> float | None:
    return round(size / GIB, digits) if size else None


# ---------------------------------------------------------------------------
# Je Betriebssystem: feste Angaben
# ---------------------------------------------------------------------------

def _macos() -> dict:
    def sysctl(name: str) -> str | None:
        return run_tool("sysctl", "-n", name) or None

    unified = platform.machine() == "arm64"
    displays = (_json(run_tool("system_profiler", "SPDisplaysDataType", "-json")) or {}).get("SPDisplaysDataType", [])
    return {"cpu": sysctl("machdep.cpu.brand_string"), "cores": _number(sysctl("hw.physicalcpu")),
            "threads": _number(sysctl("hw.logicalcpu")), "ram_bytes": _number(sysctl("hw.memsize")),
            "unified_memory": unified,
            # Bei Unified Memory hat die GPU keinen eigenen Speicher, sie nutzt den Arbeitsspeicher mit.
            "gpus": [{"name": item["sppci_model"], "cores": _number(item.get("sppci_cores")), "memory_gb": None}
                     for item in displays if item.get("sppci_model")]}


def _windows() -> dict:
    query = ("$p = @(Get-CimInstance Win32_Processor); ConvertTo-Json -Compress @{"
             "cores = ($p | Measure-Object NumberOfCores -Sum).Sum; "
             "gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })}")
    found = _json(run_tool("powershell", "-NoProfile", "-NonInteractive", "-Command", query, timeout=30)) or {}
    cpu, adapters = _windows_registry()
    names = found.get("gpus")
    # In der Registry stehen auch Karten, die nicht mehr eingebaut sind. Windows nennt nur die aktiven.
    gpus = [{"name": name, "cores": None, "memory_gb": _gib(adapters.get(name))} for name in names or adapters]
    return {"cpu": cpu, "cores": found.get("cores"), "threads": os.cpu_count(), "ram_bytes": _windows_memory()[0],
            "unified_memory": False, "gpus": gpus}


def _windows_registry() -> tuple[str | None, dict[str, int]]:
    """CPU-Name und Grafikspeicher je Adapter. Win32_VideoController nennt höchstens 4 GB, die Registry nicht."""
    try:
        import winreg
    except ImportError:
        return None, {}

    def value(path: str, name: str):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                return winreg.QueryValueEx(key, name)[0]
        except OSError:
            return None

    adapters = {}
    for number in range(16):
        path = rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{number:04d}"
        if name := value(path, "DriverDesc"):
            size = value(path, "HardwareInformation.qwMemorySize")
            adapters[name] = size if isinstance(size, int) else None
    return value(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"), adapters


def _windows_memory() -> tuple[int | None, int | None]:
    """Arbeitsspeicher gesamt und frei in Byte."""
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                    *((name, ctypes.c_ulonglong) for name in ("total", "free", "page_total", "page_free",
                                                              "virtual_total", "virtual_free", "extended_free"))]
    status = Status(length=ctypes.sizeof(Status))
    try:
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    except (AttributeError, OSError):
        return None, None
    return (status.total, status.free) if ok else (None, None)


def _linux() -> dict:
    info = _read("/proc/cpuinfo")
    name = re.search(r"^model name\s*:\s*(.+)$", info, re.M)
    cores = {tuple(re.findall(r"^(?:physical id|core id)\s*:\s*(\d+)$", block, re.M)) for block in info.split("\n\n")}
    return {"cpu": name[1] if name else None, "cores": len(cores - {()}) or None, "threads": os.cpu_count(),
            "ram_bytes": _meminfo("MemTotal"), "unified_memory": None, "gpus": []}


def _meminfo(name: str) -> int | None:
    found = re.search(rf"^{name}:\s*(\d+) kB$", _read("/proc/meminfo"), re.M)
    return int(found[1]) * 1024 if found else None


def _nvidia() -> list[dict]:
    """NVIDIA-Karten mit Speicher gesamt und frei. Leer ohne nvidia-smi."""
    rows = [line.split(", ") for line in run_tool(
        "nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version",
        "--format=csv,noheader,nounits").splitlines()]
    return [{"name": row[0], "cores": None, "memory_gb": round(int(row[1]) / 1024, 1),
             "free_gb": round(int(row[2]) / 1024, 1), "driver": row[3]}
            for row in rows if len(row) == 4 and row[1].isdigit() and row[2].isdigit()]


def _identifier(cpu: str | None, gpus: list[dict], ram_gb: float | None) -> str:
    """Kennung aus der Hardware, z. B. "apple-m4-24gb". Sie benennt Ordner und trennt Rechner in der Auswertung."""
    def short(name: str | None) -> str:
        name = re.sub(r"\((?:r|tm|c)\)|\b(?:nvidia|geforce|processor|graphics|cpu|\d+-core|with|gen intel)\b|@.*", " ",
                      (name or "").casefold())
        return re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:30].strip("-")

    # Bei mehreren GPUs zählt die mit dem größten eigenen Speicher, also nicht die im Prozessor.
    gpu = short(max(gpus, key=lambda item: item["memory_gb"] or 0)["name"]) if gpus else "ohne-gpu"
    parts = [short(cpu) or "unbekannte-cpu", gpu, f"{ram_gb:.0f}gb" if ram_gb else "ram-unbekannt"]
    return "-".join(dict.fromkeys(part for part in parts if part))


@functools.cache
def _fixed() -> dict:
    """Angaben, die sich während des Programms nicht ändern. Die Abfrage kann unter Windows einige Sekunden dauern."""
    detect = {"Darwin": _macos, "Windows": _windows, "Linux": _linux}.get(platform.system())
    data = {"cpu": None, "cores": None, "threads": os.cpu_count(), "ram_bytes": None, "unified_memory": None, "gpus": []}
    try:
        data |= detect() if detect else {}
    except Exception:  # Eine unerwartete Ausgabe darf keinen Lauf verhindern.
        pass
    ram_gb = _gib(data.pop("ram_bytes"))
    nvidia = _nvidia()
    names = {item["name"] for item in nvidia}
    gpus = [{key: value for key, value in item.items() if key != "free_gb"} for item in nvidia]
    gpus += [item for item in data["gpus"] if item["name"] not in names]
    return {"id": _identifier(data["cpu"], gpus, ram_gb),
            "system": f"{'macOS' if platform.system() == 'Darwin' else platform.system()} "
                      f"{platform.mac_ver()[0] or platform.release()}",
            "machine": platform.machine(), **data, "cpu": " ".join(data["cpu"].split()) if data["cpu"] else None,
            "ram_gb": ram_gb, "gpus": gpus}


# ---------------------------------------------------------------------------
# Angaben, die sich zwischen zwei Läufen ändern
# ---------------------------------------------------------------------------

def _free_ram_gb() -> float | None:
    if platform.system() == "Windows":
        return _gib(_windows_memory()[1])
    if platform.system() == "Linux":
        return _gib(_meminfo("MemAvailable"))
    text = run_tool("vm_stat")
    size = re.search(r"page size of (\d+)", text)
    # Inaktive Seiten gibt macOS bei Bedarf sofort her.
    pages = re.findall(r"^Pages (?:free|inactive|speculative):\s+(\d+)", text, re.M)
    return _gib(sum(map(int, pages)) * int(size[1])) if size else None


def _power() -> str | None:
    """Stromversorgung und Energieprofil, soweit das System sie nennt. Beides kann die Leistung begrenzen."""
    if platform.system() == "Darwin":
        source = re.search(r"'(AC|Battery) Power'", run_tool("pmset", "-g", "batt"))
        saving = re.search(r"lowpowermode\s+(\d)", run_tool("pmset", "-g"))
        parts = [{"AC": "Netzteil", "Battery": "Akku"}[source[1]] if source else None,
                 "Stromsparmodus" if saving and saving[1] == "1" else None]
    elif platform.system() == "Windows":
        status = (ctypes.c_ubyte * 12)()  # SYSTEM_POWER_STATUS, das erste Byte ist ACLineStatus
        try:
            online = status[0] if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)) else None
        except (AttributeError, OSError):
            online = None
        scheme = re.search(r"\((.+)\)\s*$", run_tool("powercfg", "/getactivescheme"))
        parts = [{0: "Akku", 1: "Netzteil"}.get(online), scheme[1] if scheme else None]
    else:
        return None
    return ", ".join(part for part in parts if part) or None


def model_host(base_url: str) -> str:
    """Wo rechnet das Sprachmodell? Ein Tunnel, der auf localhost endet, ist nicht zu erkennen."""
    host = urlparse(base_url).hostname or ""
    if host in LOCAL_HOSTS:
        return THIS_COMPUTER
    return PROVIDER if host == "api.openai.com" else OTHER_COMPUTER


def computer_id() -> str:
    return _fixed()["id"]


def hardware(base_url: str) -> dict:
    """Der Rechner, auf dem der Agent läuft. model_host sagt, ob dort auch das Sprachmodell rechnet."""
    nvidia = _nvidia() if any("driver" in item for item in _fixed()["gpus"]) else []
    return {**_fixed(), "ram_free_gb": _free_ram_gb(), "vram_free_gb": nvidia[0]["free_gb"] if nvidia else None,
            "power": _power(), "model_host": model_host(base_url)}


# ---------------------------------------------------------------------------
# Sprachmodell
# ---------------------------------------------------------------------------

def memory_split(size: int | None, in_vram: int | None) -> dict | None:
    """Verteilung des geladenen Modells aus den Speicherangaben von Ollama. None, wenn sie fehlen."""
    if not size or in_vram is None:
        return None
    return {"size_gb": _gib(size), "vram_gb": round(in_vram / GIB, 1),
            "gpu_percent": 100 - round(max(size - in_vram, 0) / size * 100)}


def split_text(memory: dict | None) -> str:
    """Schreibweise wie in der Ausgabe von "ollama ps"."""
    if not memory:
        return "unbekannt"
    share = memory["gpu_percent"]
    return f"{share} % GPU" if share == 100 else "100 % CPU" if share == 0 else f"{100 - share} % CPU / {share} % GPU"


def backend(data: dict, memory: dict | None) -> str | None:
    """Abgeleitet, nicht gemessen: Die Schnittstelle von Ollama nennt das Backend nicht, nur das Server-Log."""
    if not memory or data["model_host"] != THIS_COMPUTER:
        return None
    if memory["gpu_percent"] == 0:
        return "CPU"
    if data["unified_memory"] and data["system"].startswith("macOS"):
        return "Metal"
    return "CUDA" if any("nvidia" in item["name"].casefold() for item in data["gpus"]) else None


def _known(value, unit: str = "") -> str:
    return "unbekannt" if value is None else f"{value:g}{unit}".replace(".", ",") if isinstance(value, (int, float)) \
        else str(value)


def gpu_text(data: dict) -> str:
    def memory(item: dict) -> str:
        if data["unified_memory"]:
            return "nutzt den Arbeitsspeicher mit"
        return f"{_known(item['memory_gb'], ' GB')} Grafikspeicher"
    return "; ".join(f"{item['name']}{f', {cores} Kerne' if (cores := item.get('cores')) else ''} ({memory(item)})"
                     for item in data["gpus"]) or "keine erkannt"


def hardware_lines(data: dict) -> list[str]:
    memory_kind = "gemeinsam für CPU und GPU" if data["unified_memory"] else "Arbeitsspeicher"
    free_vram = f", Grafikspeicher frei {_known(data['vram_free_gb'], ' GB')}" if data["vram_free_gb"] is not None else ""
    lines = [f"RECHNER {data['id']}",
             f"  System:    {data['system']} ({data['machine']})",
             f"  Prozessor: {_known(data['cpu'])}, {_known(data['cores'])} Kerne, {_known(data['threads'])} Threads",
             f"  Speicher:  {_known(data['ram_gb'], ' GB')} {memory_kind}, frei {_known(data['ram_free_gb'], ' GB')}{free_vram}",
             f"  Grafik:    {gpu_text(data)}",
             f"  Strom:     {_known(data['power'])}"]
    if data["model_host"] != THIS_COMPUTER:
        lines.append(f"  Achtung:   Das Sprachmodell rechnet woanders ({data['model_host']}), dessen Hardware ist unbekannt.")
    return lines


def not_detected(data: dict) -> list[str]:
    """Angaben, die auf diesem Rechner fehlen und von Hand geprüft werden müssen."""
    names = {"cpu": "Prozessor", "cores": "Kerne", "ram_gb": "Arbeitsspeicher", "ram_free_gb": "freier Arbeitsspeicher",
             "power": "Stromversorgung"}
    found = [text for key, text in names.items() if data.get(key) is None]
    if not data["gpus"]:
        found.append("Grafikkarte")
    elif not data["unified_memory"] and all(item["memory_gb"] is None for item in data["gpus"]):
        found.append("Grafikspeicher")
    return found


def model_lines(data: dict, server: dict) -> list[str]:
    """server: Antwort von agent_llm.model_server()."""
    memory = server.get("memory")
    size = f", {_known(memory['size_gb'], ' GB')} belegt, davon {_known(memory['vram_gb'], ' GB')} für die GPU" if memory else ""
    name = backend(data, memory)
    return ["SPRACHMODELL",
            f"  Verteilung:    {split_text(memory)}{size}",
            f"  Backend:       {f'{name} (abgeleitet)' if name else 'unbekannt'}",
            f"  Quantisierung: {_known(server.get('quantization'))}, Kontext {_known(server.get('context_length'))} Token",
            f"  Stand:         Ollama {_known(server.get('ollama'))}, Modell {_known(server.get('model_digest'))}"]


def short_line(data: dict, memory: dict | None) -> str:
    """Eine Zeile für die Vorführung."""
    if data["model_host"] != THIS_COMPUTER:
        return f"Sprachmodell auf: {data['model_host']}"
    return f"{_known(data['cpu'])}, {_known(data['ram_gb'], ' GB')} | Modell im Speicher: {split_text(memory)}"
