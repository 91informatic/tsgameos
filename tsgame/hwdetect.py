"""Rilevamento hardware e assegnazione della fascia (low / mid / high).

La fascia decide quale profilo applicare agli emulatori PS3 e Xbox 360.
Funziona solo con la libreria standard: niente dipendenze sul sistema.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, asdict, field


@dataclass
class Hardware:
    cpu_model: str = "sconosciuta"
    threads: int = 1
    avx: bool = False
    avx2: bool = False
    ram_gb: float = 0.0
    gpu: str = "sconosciuta"
    vulkan: bool = False
    tier: str = "unsupported"
    notes: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def parse_cpuinfo(text: str) -> tuple[str, set[str]]:
    model, flags = "sconosciuta", set()
    for line in text.splitlines():
        if line.startswith("model name") and model == "sconosciuta":
            model = line.split(":", 1)[1].strip()
        elif line.startswith("flags") and not flags:
            flags = set(line.split(":", 1)[1].split())
    return model, flags


def parse_meminfo(text: str) -> float:
    m = re.search(r"MemTotal:\s+(\d+)\s+kB", text)
    return round(int(m.group(1)) / 1024 / 1024, 1) if m else 0.0


def detect_gpu() -> str:
    if shutil.which("lspci"):
        try:
            out = subprocess.run(["lspci"], capture_output=True, text=True, timeout=5).stdout
            for line in out.splitlines():
                if re.search(r"VGA|3D controller|Display controller", line):
                    return line.split(":", 2)[-1].strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return "sconosciuta"


def detect_vulkan() -> bool:
    if shutil.which("vulkaninfo"):
        try:
            r = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=10)
            return r.returncode == 0 and "deviceName" in r.stdout
        except (OSError, subprocess.SubprocessError):
            return False
    # senza vulkaninfo: presenza di un ICD installato
    for d in ("/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d"):
        if os.path.isdir(d) and os.listdir(d):
            return True
    return False


def classify(hw: Hardware) -> Hardware:
    """Assegna la fascia. Soglie pensate per PS3/360, dove conta soprattutto la CPU."""
    notes = []
    if not hw.avx:
        notes.append("CPU senza AVX: solo giochi PS3 leggeri/2D, Xbox 360 sconsigliato.")
    if hw.threads < 4:
        notes.append("Meno di 4 thread: RPCS3 e Xenia saranno molto limitati.")
    if not hw.vulkan:
        notes.append("Vulkan non rilevato: RPCS3 userà OpenGL (più lento); Xenia richiede Vulkan.")
    if hw.ram_gb and hw.ram_gb < 8:
        notes.append("Meno di 8 GB di RAM: attivare zram e chiudere tutto il resto.")

    if hw.avx and hw.threads >= 4 and hw.vulkan:
        if hw.avx2 and hw.threads >= 12 and hw.ram_gb >= 16:
            tier = "high"
        elif hw.avx2 and hw.threads >= 8:
            tier = "mid"
        else:
            tier = "low"
    elif hw.threads >= 2:
        tier = "minimal"   # parte, ma solo titoli leggeri: consigliato lo streaming
        notes.append("Fascia minima: per i giochi pesanti usare lo streaming (Sunshine/Moonlight).")
    else:
        tier = "unsupported"
    hw.tier, hw.notes = tier, notes
    return hw


def detect() -> Hardware:
    model, flags = parse_cpuinfo(_read("/proc/cpuinfo"))
    hw = Hardware(
        cpu_model=model,
        threads=os.cpu_count() or 1,
        avx="avx" in flags,
        avx2="avx2" in flags,
        ram_gb=parse_meminfo(_read("/proc/meminfo")),
        gpu=detect_gpu(),
        vulkan=detect_vulkan(),
    )
    return classify(hw)


if __name__ == "__main__":
    print(detect().to_json())
