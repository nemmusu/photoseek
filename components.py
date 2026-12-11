"""
PhotoSeek components: detects the hardware and downloads what the app needs to run
(the llama.cpp engine matching the graphics card, and the vision model).

Downloads are resumable and can be cancelled at any time.
"""

from __future__ import annotations

import json
import os
import shutil
import tarfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import engine

RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
MODEL_REPO = "LiquidAI/LFM3-VL-2B-GGUF"
USER_AGENT = f"PhotoSeek/{engine.__version__}"

# approximate sizes, shown before anything is downloaded
APPROX_MB = {"cuda": 770, "vulkan": 40, "cpu": 25, "model": 1100, "mmproj": 380}

BACKEND_LABEL = {
    "cuda": "NVIDIA graphics card (CUDA)",
    "vulkan": "Any graphics card (Vulkan)",
    "cpu": "Processor only (slow)",
}


class Cancelled(Exception):
    pass


@dataclass
class Download:
    label: str
    url: str
    dest: Path
    size: int = 0  # 0 = unknown until the server answers


# progress(label, done_bytes, total_bytes)
Progress = Callable[[str, int, int], None]


def sizes_mb(cfg: engine.Settings, backend: str) -> dict:
    """Approximate download size of each missing part, for the chosen backend."""
    m = all_missing(cfg)
    return {
        "engine": APPROX_MB[backend] if m["engine"] else 0,
        "model": (APPROX_MB["model"] if m["model"] else 0) + (APPROX_MB["mmproj"] if m["mmproj"] else 0),
    }


# llama.cpp release files: Windows zips and Linux (Ubuntu) tarballs
PLATFORM = "win" if engine.WINDOWS else "ubuntu"
ARCHIVE = ".zip" if engine.WINDOWS else ".tar.gz"


def _linux_gpu_vendors() -> set:
    """PCI vendor ids of the display adapters (0x10de NVIDIA, 0x1002 AMD, 0x8086 Intel)."""
    vendors = set()
    for f in Path("/sys/class/drm").glob("card*/device/vendor"):
        try:
            vendors.add(f.read_text().strip().lower())
        except OSError:
            pass
    return vendors


def recommended_backend() -> str:
    if engine.detect_nvidia():
        return "cuda"
    if engine.WINDOWS:
        system32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
        return "vulkan" if (system32 / "vulkan-1.dll").exists() else "cpu"
    # Linux often has a software-only Vulkan driver: Vulkan only with a real AMD/Intel GPU
    return "vulkan" if _linux_gpu_vendors() & {"0x1002", "0x8086"} else "cpu"


def hardware_summary() -> str:
    gpu = engine.detect_nvidia()
    if gpu:
        return f"{gpu['name']} · {gpu['vram_mb'] / 1024:.0f} GB"
    return "No NVIDIA graphics card detected"


def _open(url: str, headers: Optional[dict] = None, timeout: int = 30):
    h = {"User-Agent": USER_AGENT}
    h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)


def fetch(dl: Download, progress: Progress, cancel: threading.Event) -> None:
    """Download to dl.dest through a .part file, resuming a previous partial download."""
    dl.dest.parent.mkdir(parents=True, exist_ok=True)
    part = dl.dest.with_name(dl.dest.name + ".part")
    last_err: Optional[Exception] = None
    for attempt in range(6):
        if cancel.is_set():
            raise Cancelled()
        have = part.stat().st_size if part.exists() else 0
        try:
            try:
                resp = _open(dl.url, {"Range": f"bytes={have}-"} if have else None)
            except urllib.error.HTTPError as e:
                if e.code == 416 and have:      # already complete
                    break
                raise
            with resp:
                if have and resp.status != 206:  # server ignored the range: start over
                    have = 0
                total = have + int(resp.headers.get("Content-Length") or 0)
                with part.open("ab" if have else "wb") as f:
                    done, last = have, 0.0
                    while True:
                        if cancel.is_set():
                            raise Cancelled()
                        chunk = resp.read(1 << 18)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if time.time() - last > 0.1:
                            last = time.time()
                            progress(dl.label, done, total)
                if total and done < total:
                    raise IOError("connection closed early")
                progress(dl.label, done, total or done)
                break
        except Cancelled:
            raise
        except Exception as e:  # network hiccup: wait and resume
            last_err = e
            if cancel.wait(min(2 * (attempt + 1), 10)):
                raise Cancelled()
    else:
        raise RuntimeError(f"Could not download {dl.label}.\nCheck your internet connection and try again.\n\n"
                           f"({last_err})")
    os.replace(part, dl.dest)


def _pick_engine_assets(backend: str) -> tuple:
    """Latest llama.cpp release: (tag, [(name, url, size), ...]) for the chosen backend."""
    with _open(RELEASES_API) as r:
        releases = json.loads(r.read())
    for rel in releases:
        assets = {a["name"]: a for a in rel.get("assets", [])}
        cpu_suffix = "-bin-win-cpu-x64.zip" if engine.WINDOWS else "-bin-ubuntu-x64.tar.gz"
        if not any(n.startswith("llama-") and n.endswith(cpu_suffix) for n in assets):
            continue  # release still being published
        picked = []
        if backend == "cuda":
            cuda = sorted(
                (tuple(int(x) for x in n.split("-cuda-")[1].split("-x64")[0].split(".")), n)
                for n in assets if n.startswith("llama-") and f"-bin-{PLATFORM}-cuda-" in n and n.endswith("-x64" + ARCHIVE)
            )
            if not cuda:
                continue
            gpu = engine.detect_nvidia()
            # the newest CUDA runtime needs a recent driver; older drivers get the older one
            ver, name = cuda[-1] if (gpu and gpu["driver"] >= 580) else cuda[0]
            picked.append(name)
            # the CUDA runtime libraries come in a separate file
            v = ".".join(map(str, ver))
            runtime = next((n for n in assets if n.startswith("cudart-") and
                            n.endswith(f"-bin-{PLATFORM}-cuda-{v}-x64{ARCHIVE}")), None)
            if runtime:
                picked.append(runtime)
        else:
            kind = "" if (backend == "cpu" and not engine.WINDOWS) else f"{backend}-"
            name = next((n for n in assets if n.startswith("llama-") and
                         n.endswith(f"-bin-{PLATFORM}-{kind}x64{ARCHIVE}")), None)
            if not name:
                continue
            picked.append(name)
        return rel["tag_name"], [(n, assets[n]["browser_download_url"], assets[n]["size"]) for n in picked]
    raise RuntimeError("No suitable llama.cpp release was found. Please try again later.")


def check_disk_space(need_mb: int) -> None:
    engine.DATA_DIR.mkdir(parents=True, exist_ok=True)
    free_mb = shutil.disk_usage(engine.DATA_DIR).free // (1 << 20)
    if free_mb < need_mb + 500:
        raise RuntimeError(f"Not enough free disk space: about {need_mb / 1024:.1f} GB are needed, "
                           f"{free_mb / 1024:.1f} GB are available.")


def install_engine(backend: str, progress: Progress, cancel: threading.Event,
                   status: Callable[[str], None]) -> Path:
    status("Looking for the latest AI engine…")
    tag, assets = _pick_engine_assets(backend)
    staging = engine.RUNTIME_DIR.with_name("llama.new")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    for name, url, size in assets:
        z = engine.DOWNLOAD_DIR / name
        if not (z.exists() and z.stat().st_size == size):
            fetch(Download(f"AI engine ({tag})", url, z, size), progress, cancel)
        if z.stat().st_size != size:
            z.unlink(missing_ok=True)
            raise RuntimeError("The AI engine download was incomplete. Please try again.")
        status("Unpacking the AI engine…")
        _unpack(z, staging)
        z.unlink(missing_ok=True)
    exe_name = f"llama-server{engine.EXE}"
    if not (staging / exe_name).is_file():
        raise RuntimeError("The downloaded AI engine package looks broken. Please try again.")
    if not engine.WINDOWS:
        os.chmod(staging / exe_name, 0o755)
        engine.provide_engine_libs(staging)
    shutil.rmtree(engine.RUNTIME_DIR, ignore_errors=True)
    os.replace(staging, engine.RUNTIME_DIR)
    return engine.RUNTIME_DIR / exe_name


def _unpack(archive: Path, dest: Path) -> None:
    """Unpack a zip or tar.gz into dest. A single top-level folder in the archive is
    flattened, so the files of several archives end up side by side."""
    tmp = dest.with_name(dest.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        if archive.name.endswith(".zip"):
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(tmp)
        else:
            with tarfile.open(archive) as tf:
                try:
                    tf.extractall(tmp, filter="data")   # keeps the execute permission, refuses unsafe paths
                except TypeError:                       # Python without extraction filters
                    tf.extractall(tmp)
        root = tmp
        while True:
            entries = list(root.iterdir())
            if len(entries) == 1 and entries[0].is_dir() and not entries[0].is_symlink():
                root = entries[0]
            else:
                break
        for f in entries:
            target = dest / f.name
            if target.is_dir() and f.is_dir() and not f.is_symlink():
                shutil.copytree(f, target, symlinks=True, dirs_exist_ok=True)
            else:
                if target.exists() or target.is_symlink():
                    target.unlink()
                shutil.move(str(f), str(target))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def install_model_file(name: str, label: str, progress: Progress, cancel: threading.Event) -> Path:
    dest = engine.MODELS_DIR / name
    url = f"https://huggingface.co/{MODEL_REPO}/resolve/main/{name}?download=true"
    fetch(Download(label, url, dest), progress, cancel)
    return dest


def all_missing(cfg: engine.Settings) -> dict:
    return cfg.missing()


def install_missing(cfg: engine.Settings, backend: str, progress: Progress,
                    cancel: threading.Event, status: Callable[[str], None]) -> None:
    """Download every missing component and point the settings at it."""
    missing = all_missing(cfg)
    sizes = sizes_mb(cfg, backend)
    check_disk_space(sizes["engine"] * 2 + sizes["model"])
    if missing["engine"]:
        cfg.llama_server = str(install_engine(backend, progress, cancel, status))
        engine.save_settings(cfg)
    if missing["model"]:
        status("Downloading the vision model…")
        cfg.model = str(install_model_file(engine.MODEL_NAME, "Vision model", progress, cancel))
        engine.save_settings(cfg)
    if missing["mmproj"]:
        status("Downloading the vision model…")
        cfg.mmproj = str(install_model_file(engine.MMPROJ_NAME, "Vision model (image part)", progress, cancel))
        engine.save_settings(cfg)
    shutil.rmtree(engine.DOWNLOAD_DIR, ignore_errors=True)
