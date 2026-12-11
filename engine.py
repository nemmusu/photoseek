"""
PhotoSeek engine: folder/zip scanning, llama-server management and YES/NO image
classification with a local vision LLM (llama.cpp).

No Qt dependency: the user interface lives in photoseek.py.
"""

from __future__ import annotations

import atexit
import base64
import ctypes
import hashlib
import io
import json
import os
import re
import socket
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageOps

try:
    import pillow_heif  # type: ignore
    pillow_heif.register_heif_opener()
except ImportError:
    pass

APP_NAME = "PhotoSeek"
__version__ = "1.5.0"

FROZEN = getattr(sys, "frozen", False)
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
# bundled resources (icon): next to the sources, or inside the PyInstaller bundle
RES_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "assets"


def _data_dir() -> Path:
    override = os.environ.get("PHOTOSEEK_DATA")
    if override:
        return Path(override)
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


DATA_DIR = _data_dir()
STATE_DIR = DATA_DIR / "state"
TMP_DIR = DATA_DIR / "tmp"
RUNTIME_DIR = DATA_DIR / "runtime" / "llama"
MODELS_DIR = DATA_DIR / "models"
DOWNLOAD_DIR = DATA_DIR / "downloads"
SETTINGS_FILE = DATA_DIR / "settings.json"
SERVER_LOG = DATA_DIR / "llama-server.log"
SERVER_PID = DATA_DIR / "llama-server.pid"   # Linux: lets the next start clean up after a crash
APP_LOG = DATA_DIR / "photoseek.log"

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff", ".gif"}
THUMB_SIDE = 224
CTX_PER_SLOT = 2048

MODEL_NAME = "LFM3-VL-2B-Q4_K_M.gguf"
MMPROJ_NAME = "mmproj-LFM3-VL-2B-F16.gguf"

# the model downloaded by versions up to 1.4, replaced by LFM3-VL
OLD_MODEL = (MODELS_DIR / "Qwen3.5-4B-Q4_K_M.gguf", MODELS_DIR / "mmproj-F16.gguf")
# downloads made by earlier versions that are no longer used
RETIRED = (MODELS_DIR / "jev-multimodal-qwen3.5-4b", DATA_DIR / "runtime" / "cuda12",
           MODELS_DIR / "siglip2-base-patch16-224", DATA_DIR / "index") + OLD_MODEL

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def child_env(extra_lib_dir: Optional[Path] = None) -> dict:
    """Environment for programs started by PhotoSeek. A frozen Linux build points
    LD_LIBRARY_PATH at its own libraries; other programs must not inherit that."""
    env = dict(os.environ)
    if WINDOWS:
        return env
    if FROZEN:
        orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if orig is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = orig
    if extra_lib_dir:
        env["LD_LIBRARY_PATH"] = os.pathsep.join(p for p in (str(extra_lib_dir), env.get("LD_LIBRARY_PATH")) if p)
    return env


# ----------------------------- Settings -----------------------------
@dataclass
class Settings:
    llama_server: str = ""
    model: str = ""
    mmproj: str = ""
    parallel: int = 0          # 0 = automatic (based on the graphics card)
    max_side: int = 768
    # user interface state
    sources: list = field(default_factory=list)
    history: list = field(default_factory=list)
    recursive: bool = True
    in_zips: bool = True
    broad: bool = True
    dest_dir: str = ""
    thumb_size: int = 160

    def fill_defaults(self) -> None:
        # version 1.2 could point these at a bundled decision-model engine that no longer exists
        if "engine-jev" in self.llama_server.replace("/", "\\").lower().split("\\"):
            self.llama_server = self.model = self.mmproj = ""
        # the model PhotoSeek downloaded itself is replaced; a model chosen by hand is kept
        if self.model and Path(self.model) == OLD_MODEL[0]:
            self.model = self.mmproj = ""
        if not self.llama_server:
            self.llama_server = str(RUNTIME_DIR / f"llama-server{EXE}")
        if not self.model:
            self.model = str(MODELS_DIR / MODEL_NAME)
        if not self.mmproj:
            self.mmproj = str(MODELS_DIR / MMPROJ_NAME)
        if not self.dest_dir:
            self.dest_dir = str(Path.home() / "Pictures" / "PhotoSeek")
        in_use = {Path(self.model), Path(self.mmproj)}
        for old in RETIRED:
            if old in in_use:
                continue
            if old.is_dir():
                shutil.rmtree(old, ignore_errors=True)
            elif old.is_file():
                try:
                    old.unlink()
                except OSError:
                    pass

    def missing(self) -> dict:
        """Which components are not installed yet."""
        return {
            "engine": not Path(self.llama_server).is_file(),
            "model": not Path(self.model).is_file(),
            "mmproj": not Path(self.mmproj).is_file(),
        }

    def ready(self) -> bool:
        return not any(self.missing().values())


def load_settings() -> Settings:
    s = Settings()
    if SETTINGS_FILE.exists():
        try:
            raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            for k, v in raw.items():
                if hasattr(s, k):
                    setattr(s, k, v)
        except (OSError, ValueError):
            pass
    s.fill_defaults()
    return s


def save_settings(s: Settings) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _atomic_write(SETTINGS_FILE, json.dumps(asdict(s), indent=2, ensure_ascii=False))


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ----------------------------- Prompt -----------------------------
def split_terms(query: str) -> list:
    """The separate things a search asks for: "cats, dogs; red cars" -> ["cats", "dogs", "red cars"].
    Commas, semicolons and new lines separate them; a photo matches when it shows any of them."""
    terms = []
    for part in re.split(r"[,;\n]+", query):
        part = " ".join(part.split()).strip(" .").replace('"', "'")
        if part and part.lower() not in (t.lower() for t in terms):
            terms.append(part)
    return terms


def build_prompt(query: str, broad: bool = True) -> str:
    terms = split_terms(query)
    if len(terms) <= 1:
        q = terms[0] if terms else ""
        if broad:
            rule = ("Answer YES if the photo shows it, even partially, as a detail or a part of it, "
                    "or shows something closely related to it.")
        else:
            rule = "Answer YES only if it is clearly visible as a main subject of the photo."
        return (f'Look at this photo. The user is searching their photo library for: "{q}". '
                f"{rule} Answer NO otherwise. Reply with only YES or NO.")
    listed = "\n".join(f'{i}. "{t}"' for i, t in enumerate(terms, 1))
    if broad:
        rule = ("An item counts if the photo shows it, even partially, as a detail or a part of it, "
                "or shows something closely related to it.")
    else:
        rule = "An item counts only if it is clearly visible as a main subject of the photo."
    return ("Look at this photo. The user is searching their photo library for these things:\n"
            f"{listed}\n{rule} Check every item on its own. "
            "Reply with only the numbers of the items that count, separated by commas. "
            "Reply with 0 if none of them counts.")


def parse_answer(answer: str, n_terms: int = 1):
    """The model's reply as a result: False, True (single search), or the list of the
    numbers (from 1) of the search terms the photo shows."""
    answer = re.sub(r"<think>.*?</think>", "", answer or "", flags=re.S).strip().upper()
    if n_terms <= 1:
        return answer.startswith("YES")
    found = sorted({int(x) for x in re.findall(r"\d+", answer) if 1 <= int(x) <= n_terms})
    return found or False


# ----------------------------- Items and scanning -----------------------------
@dataclass(frozen=True)
class Item:
    key: str            # identifies the file (changes when the file changes)
    source: str         # path of the image file, or of the zip archive
    member: str = ""    # name inside the zip ("" for a plain file)

    @property
    def name(self) -> str:
        return Path(self.member).name if self.member else Path(self.source).name

    @property
    def display(self) -> str:
        return f"{self.source}  →  {self.member}" if self.member else self.source


def _zip_items(zp: Path) -> list:
    out = []
    try:
        st = zp.stat()
        with zipfile.ZipFile(zp) as zf:
            for info in zf.infolist():
                if info.is_dir() or Path(info.filename).suffix.lower() not in IMG_EXT:
                    continue
                if Path(info.filename).name.startswith("._"):  # macOS metadata
                    continue
                key = f"{zp}|{st.st_size}|{st.st_mtime_ns}::{info.filename}|{info.CRC}"
                out.append(Item(key, str(zp), info.filename))
    except (OSError, zipfile.BadZipFile):
        pass
    return out


def _file_item(p: Path) -> Optional[Item]:
    try:
        st = p.stat()
    except OSError:
        return None
    return Item(f"{p}|{st.st_size}|{st.st_mtime_ns}", str(p))


def scan(sources, recursive: bool, in_zips: bool, stop: threading.Event,
         progress: Optional[Callable[[int], None]] = None) -> list:
    """List every image in the given locations (folders, zip archives or single files)."""
    items, seen = [], set()

    def add(new):
        for it in new:
            if it and it.key not in seen:
                seen.add(it.key)
                items.append(it)
        if progress:
            progress(len(items))

    def handle(p: Path, explicit: bool):
        ext = p.suffix.lower()
        if ext == ".zip" and (in_zips or explicit):
            add(_zip_items(p))
        elif ext in IMG_EXT:
            add([_file_item(p)])

    for src in sources:
        if stop.is_set():
            break
        p = Path(src)
        if p.is_file():
            handle(p, explicit=True)
        elif p.is_dir():
            for root, dirs, files in os.walk(p, onerror=lambda e: None):
                if stop.is_set():
                    break
                dirs.sort()
                for f in sorted(files):
                    handle(Path(root) / f, explicit=False)
                if not recursive:
                    break
    return items


def read_item(item: Item, zip_cache: Optional[dict] = None) -> bytes:
    if not item.member:
        return Path(item.source).read_bytes()
    if zip_cache is None:
        with zipfile.ZipFile(item.source) as zf:
            return zf.read(item.member)
    zf = zip_cache.get(item.source)
    if zf is None:
        zf = zip_cache[item.source] = zipfile.ZipFile(item.source)
    return zf.read(item.member)


def extract_to_temp(item: Item) -> Path:
    """A path that can be opened: the file itself, or a temporary copy when it lives in a zip."""
    if not item.member:
        return Path(item.source)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(item.key.encode("utf-8")).hexdigest()[:10]
    dest = TMP_DIR / f"{h}_{item.name}"
    if not dest.exists():
        dest.write_bytes(read_item(item))
    return dest


_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def clean_name(stem: str) -> str:
    """Make a user-typed file name safe for Windows."""
    return _BAD_CHARS.sub("_", stem).strip().rstrip(". ")[:150]


def copy_item(item: Item, dest_dir: Path, zip_cache: Optional[dict] = None,
              new_stem: Optional[str] = None) -> Path:
    """Copy a photo. new_stem replaces the name (the extension is always kept)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    orig = Path(item.name)
    stem = clean_name(new_stem) if new_stem else ""
    stem = stem or orig.stem
    dest = dest_dir / f"{stem}{orig.suffix}"
    n = 2
    while dest.exists():
        dest = dest_dir / f"{stem}_{n}{orig.suffix}"
        n += 1
    dest.write_bytes(read_item(item, zip_cache))
    return dest


def clear_temp() -> None:
    if TMP_DIR.is_dir():
        for f in TMP_DIR.iterdir():
            try:
                f.unlink()
            except OSError:
                pass


# ----------------------------- State (resume) -----------------------------
class State:
    """Answers already obtained for one search: {file key: True/False}."""

    def __init__(self, prompt: str, cfg: Settings):
        ident = f"{prompt}|{Path(cfg.model).name}|{cfg.max_side}"
        self.path = STATE_DIR / (hashlib.sha1(ident.encode("utf-8")).hexdigest()[:16] + ".json")
        self.prompt = prompt
        self.lock = threading.Lock()
        self.data: dict = {}
        self.dirty = 0
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8")).get("results", {})
            except (OSError, ValueError):
                self.data = {}

    def get(self, key: str):
        return self.data.get(key)

    def set(self, key: str, value: bool) -> None:
        with self.lock:
            self.data[key] = value
            self.dirty += 1
            if self.dirty >= 64:
                self._save()

    def reset(self) -> None:
        with self.lock:
            self.data = {}
            self._save()

    def save(self) -> None:
        with self.lock:
            self._save()

    def _save(self) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        _atomic_write(self.path, json.dumps({"prompt": self.prompt, "results": self.data}))
        self.dirty = 0


# ----------------------------- Hardware -----------------------------
_nvidia_cache: list = []


def detect_nvidia() -> Optional[dict]:
    """NVIDIA card info via nvidia-smi, or None (asked once per run)."""
    if not _nvidia_cache:
        _nvidia_cache.append(_query_nvidia())
    return _nvidia_cache[0]


def _query_nvidia() -> Optional[dict]:
    smi = shutil.which("nvidia-smi")
    if not smi and not WINDOWS and Path("/usr/lib/wsl/lib/nvidia-smi").exists():
        smi = "/usr/lib/wsl/lib/nvidia-smi"   # Windows Subsystem for Linux
    if not smi:
        return None
    try:
        out = subprocess.run(
            [smi, "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW, env=child_env(),
        ).stdout.strip().splitlines()
        name, driver, mem = [x.strip() for x in out[0].split(",")]
        return {"name": name, "driver": int(driver.split(".")[0]), "vram_mb": int(mem)}
    except Exception:
        return None


def auto_parallel() -> int:
    gpu = detect_nvidia()
    if not gpu:
        return 2
    if gpu["vram_mb"] >= 16000:
        return 8
    return 4 if gpu["vram_mb"] >= 8000 else 2


# ----------------------------- llama-server -----------------------------
def _kill_on_close_job():
    """Windows job object: the server is killed even if PhotoSeek crashes."""
    try:
        from ctypes import wintypes
        k = ctypes.windll.kernel32

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                        ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class EXT(ctypes.Structure):
            _fields_ = [("Basic", BASIC), ("Io", ctypes.c_ulonglong * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        job = k.CreateJobObjectW(None, None)
        info = EXT()
        info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            return None
        return job
    except Exception:
        return None


# Libraries the official Linux llama.cpp build expects from the system. Distributions that
# moved to a newer version no longer have them: the copies bundled with PhotoSeek are used.
ENGINE_SYSTEM_LIBS = ("libssl.so.3", "libcrypto.so.3")


def _system_has_lib(name: str) -> bool:
    try:
        out = subprocess.run(["/sbin/ldconfig", "-p"], capture_output=True, text=True, timeout=10,
                             env=child_env()).stdout
        return f"{name} " in out
    except (OSError, subprocess.SubprocessError):
        return any(Path(d, name).exists() for d in ("/usr/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu",
                                                     "/usr/lib64", "/usr/lib"))


def provide_engine_libs(engine_dir: Path) -> None:
    """Linux: copy the bundled libraries the engine needs and the system lacks next to the engine."""
    bundle = getattr(sys, "_MEIPASS", None)
    if WINDOWS or not bundle:
        return
    for name in ENGINE_SYSTEM_LIBS:
        src, dst = Path(bundle, name), engine_dir / name
        if src.exists() and not dst.exists() and not _system_has_lib(name):
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass


def _engine_error(log: Path) -> str:
    """A plain explanation of why the engine stopped, from the end of its log."""
    try:
        tail = log.read_text(encoding="utf-8", errors="replace")[-4000:]
    except OSError:
        tail = ""
    lib = re.search(r"error while loading shared libraries: ([^:\s]+)", tail)
    if lib:
        return (f"The AI engine could not start: this system is missing the library {lib.group(1)}.\n\n"
                "Try “AI components…” in Settings to download the engine again, or choose another "
                f"engine build there.\n\nDetails: {log}")
    last = next((l.strip() for l in reversed(tail.splitlines()) if l.strip()), "")
    return ("The AI engine could not start. Your graphics card may not have enough free memory, "
            "or its driver may need an update."
            + (f"\n\nLast message from the engine:\n{last[-300:]}" if last else "")
            + f"\n\nDetails: {log}")


def _kill_leftover_server() -> None:
    """Linux: an engine left running by a PhotoSeek that crashed is stopped at the next start."""
    try:
        pid = int(SERVER_PID.read_text())
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")[0]
        if Path(os.fsdecode(cmdline)).name == "llama-server":
            os.kill(pid, 15)
    except (OSError, ValueError):
        pass
    SERVER_PID.unlink(missing_ok=True)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    """Starts llama-server on demand and keeps it running between searches."""

    def __init__(self):
        self.proc: Optional[subprocess.Popen] = None
        self.signature = None
        self.port = 0
        self.parallel = 1
        self._log = None
        self._job = _kill_on_close_job() if WINDOWS else None
        if not WINDOWS:
            _kill_leftover_server()
        atexit.register(self.stop)  # also when the app ends without closing its window

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def alive(self) -> bool:
        if not self.proc or self.proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"{self.url}/health", timeout=3) as r:
                return r.status == 200
        except Exception:
            return False

    def ensure(self, cfg: Settings, stop: threading.Event,
               status: Callable[[str], None] = lambda s: None) -> None:
        parallel = cfg.parallel or auto_parallel()
        sig = (cfg.llama_server, cfg.model, cfg.mmproj, parallel)
        if self.proc and self.proc.poll() is None and sig != self.signature:
            self.stop()  # settings changed: restart
        if self.alive():
            return
        self.stop()
        if not cfg.ready():
            raise RuntimeError("The AI components are not installed yet.")
        if not WINDOWS and Path(cfg.llama_server).parent == RUNTIME_DIR:
            provide_engine_libs(RUNTIME_DIR)
        self.port, self.parallel = _free_port(), parallel
        cmd = [
            cfg.llama_server,
            "-m", cfg.model,
            "--mmproj", cfg.mmproj,
            "--host", "127.0.0.1", "--port", str(self.port),
            "-ngl", "99",
            "-fa", "on",
            "-c", str(CTX_PER_SLOT * parallel),
            "-np", str(parallel),
            "--reasoning", "off",
            "--jinja",
        ]
        status("Loading the AI model…")
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._log = SERVER_LOG.open("w", encoding="utf-8")
        exe_dir = Path(cfg.llama_server).parent
        self.proc = subprocess.Popen(
            cmd, stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            cwd=str(exe_dir), creationflags=NO_WINDOW, env=child_env(None if WINDOWS else exe_dir),
            start_new_session=not WINDOWS,
        )
        if not WINDOWS:
            try:
                SERVER_PID.write_text(str(self.proc.pid))
            except OSError:
                pass
        if self._job:
            try:
                ctypes.windll.kernel32.AssignProcessToJobObject(self._job, int(self.proc._handle))
            except Exception:
                pass
        self.signature = sig
        t0 = time.time()
        while time.time() - t0 < 600:
            if stop.is_set():
                self.stop()
                return
            if self.proc.poll() is not None:
                self.stop()
                raise RuntimeError(_engine_error(SERVER_LOG))
            if self.alive():
                return
            time.sleep(0.5)
        self.stop()
        raise RuntimeError(f"The AI engine did not become ready in time.\n\nDetails: {SERVER_LOG}")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        if not WINDOWS:
            SERVER_PID.unlink(missing_ok=True)
        if self._log:
            self._log.close()
            self._log = None


# ----------------------------- Classification -----------------------------
def prepare_image(raw: bytes, max_side: int):
    """Returns (jpeg for the model, jpeg thumbnail)."""
    img = Image.open(io.BytesIO(raw))
    img.draft("RGB", (max_side, max_side))  # JPEG: decode at the smallest scale that is still large enough
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue(), _thumb(img)


def _thumb(img) -> bytes:
    img.thumbnail((THUMB_SIDE, THUMB_SIDE))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return buf.getvalue()


def make_thumb(raw: bytes) -> bytes:
    img = Image.open(io.BytesIO(raw))
    img.draft("RGB", (THUMB_SIDE * 2, THUMB_SIDE * 2))  # reduced JPEG decoding: much faster
    img = ImageOps.exif_transpose(img).convert("RGB")
    return _thumb(img)


def ask_model(base_url: str, prompt: str, img_bytes: bytes, n_terms: int = 1):
    data_uri = "data:image/jpeg;base64," + base64.b64encode(img_bytes).decode("ascii")
    payload = {
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": data_uri}},
                {"type": "text", "text": prompt},
            ],
        }],
        "temperature": 0,
        "max_tokens": 8 if n_terms <= 1 else min(8 + 4 * n_terms, 256),
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        answer = json.loads(r.read())["choices"][0]["message"]["content"] or ""
    return parse_answer(answer, n_terms)


# on_result(item, match, thumb, error, cached)
#   match: False, True, or the list of matching term numbers; None on error
#   thumb: JPEG bytes, only for matches
ResultCb = Callable[[Item, object, Optional[bytes], str, bool], None]


def run_search(cfg: Settings, server: Optional[Server], prompt: str, items: list, state: State,
               on_result: ResultCb, stop: threading.Event, pause: threading.Event,
               n_terms: int = 1) -> None:
    """Classify the items. Those already known in the state are not sent to the model again.
    n_terms: how many separate things the prompt asks for (see split_terms)."""
    zip_cache: dict = {}
    # a few more workers than server slots: photos are being prepared while others are analysed
    workers = (server.parallel if server else 4) + 4
    sem = threading.Semaphore(workers * 2)  # bounds the images held in memory

    def job_cached(item: Item, raw: bytes):
        try:
            on_result(item, state.get(item.key) or True, make_thumb(raw), "", True)
        except Exception as e:
            on_result(item, None, None, f"{type(e).__name__}: {e}", True)

    def job_new(item: Item, raw: bytes):
        try:
            img_bytes, thumb = prepare_image(raw, cfg.max_side)
        except Exception as e:
            on_result(item, None, None, f"unreadable image ({e})", False)
            return
        del raw
        last = None
        for _ in range(3):
            if stop.is_set():
                return
            try:
                match = ask_model(server.url, prompt, img_bytes, n_terms)
                break
            except Exception as e:
                last = e
                time.sleep(2)
        else:
            on_result(item, None, None, f"the AI engine did not answer ({last})", False)
            return
        state.set(item.key, match)
        on_result(item, match, thumb if match else None, "", False)

    # known results first (they show up immediately), then the new work
    ordered = sorted(items, key=lambda it: state.get(it.key) is None)
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for item in ordered:
                while pause.is_set() and not stop.is_set():
                    time.sleep(0.1)
                if stop.is_set():
                    break
                known = state.get(item.key)
                if known is not None and not known:
                    on_result(item, False, None, "", True)
                    continue
                sem.acquire()
                try:
                    raw = read_item(item, zip_cache)
                except Exception as e:
                    sem.release()
                    on_result(item, None, None, f"could not read the file ({e})", bool(known))
                    continue
                fut = pool.submit(job_cached if known else job_new, item, raw)
                fut.add_done_callback(lambda f: sem.release())
                del raw
    finally:
        for zf in zip_cache.values():
            zf.close()
        state.save()
