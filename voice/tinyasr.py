"""Offline TinyASR. One locked WASM store, independent sessions per recording."""
from __future__ import annotations

from contextlib import contextmanager
import atexit
import gzip
import hashlib
from itertools import chain
import json
from pathlib import Path
import tempfile
import threading
import time
from urllib.request import urlopen

from config.settings import APP_PATHS, STT_LANGUAGE

REVISION = "8bdecc4d2bdd3eb53f3c7961372f8b102ea86dd0"
CACHE = APP_PATHS.cache_dir / "tinyasr" / REVISION
DIGESTS = {
    "tinyasr.wasm": "feaf674f85b66ff80243397f3c10f103d5eef92ffae277490601ea45af2eb0e7",
    "en-ru-uk.tzf": "78ab8bfdf294829dcc804ec9403283bb9ce4e69483ea59812c49ea5934b7ee69",
    "silero_vad.onnx": "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31",
}


def cache_complete() -> bool:
    return all((CACHE / name).is_file() for name in DIGESTS)


def verified(path: Path) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGESTS[path.name]:
        raise ValueError(f"TinyASR checksum mismatch: {path.name}")
    return data


def asset(name: str) -> bytes:
    target = CACHE / name
    if target.exists():
        return verified(target)
    if not APP_PATHS.source_compat:
        raise RuntimeError("Установи TinyASR в окне «Первый запуск и обновления».")
    return install_asset(name)


def install_asset(name: str) -> bytes:
    if name not in DIGESTS:
        raise ValueError("Unknown TinyASR asset")
    target = CACHE / name
    if target.is_file():
        try:
            return verified(target)
        except ValueError:
            pass  # Replace corrupt assets only after a verified download.
    CACHE.mkdir(parents=True, exist_ok=True)
    wasm = name.endswith(".wasm")
    source = "web/" + name if wasm else "models/" + name + ".gz"
    url = f"https://raw.githubusercontent.com/dkaraush/tinyasr/{REVISION}/{source}"
    import certifi
    import ssl

    with urlopen(url, timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as response:
        reader = response if wasm else gzip.GzipFile(fileobj=response)
        data = reader.read(40 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError(f"TinyASR checksum mismatch: {name}")
    with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as out:
        tmp = Path(out.name)
        out.write(data)
    try:
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return data


def join_words(words):
    return "".join(("" if w.get("join") else " ") + w["text"] for w in words).strip()


class Transcript:
    def __init__(self):
        self.ended = False
        self.words = []
        self.pending = []

    def update(self, events):
        for event in events:
            kind = event["type"]
            if kind == "eou":
                self.ended = event["p"] >= 0.9
            elif kind == "partial":
                self.pending = event["open"] + event["tail"]
                if self.pending:
                    self.ended = False
            elif kind in ("replace", "commit"):
                if kind == "replace":
                    self.words.clear()
                self.words.extend(event["words"])
                self.pending = []

    @property
    def text(self):
        return join_words(self.words)

    @property
    def preview(self):
        return join_words(self.words + self.pending)


class _Runtime:
    def __init__(self):
        import wasmtime as wasm

        self.lock = threading.Lock()
        self.store = wasm.Store()
        module = wasm.Module(self.store.engine, asset("tinyasr.wasm"))
        clock = wasm.Func(self.store, module.imports[0].type, time.monotonic)
        self.exports = wasm.Instance(self.store, module, [clock]).exports(self.store)
        self.memory = self.exports["memory"]
        self.error = self.call("alloc", 512)
        with self.buffer(asset("en-ru-uk.tzf")) as model, self.buffer(asset("silero_vad.onnx")) as vad:
            self.model = self.checked("load", *model, *vad)

    def close(self):
        with self.lock:
            self.store.close()
            self.store.engine.close()

    def call(self, name, *args):
        return self.exports["tinyasr_" + name](self.store, *args)

    def checked(self, name, *args):
        ptr = self.call(name, *args, self.error, 512)
        if not ptr:
            raise RuntimeError(f"TinyASR {name}: {self.string(self.error)}")
        return ptr

    @contextmanager
    def buffer(self, data):
        size = len(data)
        ptr = self.call("alloc", size)
        try:
            self.memory.write(self.store, data, ptr)
            yield ptr, size
        finally:
            self.call("dealloc", ptr, size)

    def string(self, ptr):
        if not ptr:
            raise RuntimeError("Empty TinyASR response")
        data = bytearray()
        while True:
            chunk = self.memory.read(self.store, ptr, ptr + 4096)
            if not chunk:
                raise RuntimeError("Invalid TinyASR response")
            if 0 in chunk:
                data.extend(chunk[:chunk.index(0)])
                return data.decode()
            data.extend(chunk)
            ptr += len(chunk)


_instance = None
_init_lock = threading.Lock()


def runtime():
    global _instance
    with _init_lock:
        if _instance is None:
            _instance = _Runtime()
            atexit.register(_instance.close)
        return _instance


def _resampler():
    import av
    return av.AudioResampler(format="flt", layout="mono", rate=16000)


class Stream:
    def __init__(self, rate):
        self.rate = rate
        self.resampler = _resampler()
        self.transcript = Transcript()
        self.rt = rt = runtime()
        with rt.lock, rt.buffer(STT_LANGUAGE.encode() + b"\0") as lang:
            self.session = rt.checked("session_new", rt.model, lang[0], rt.call("clock"), 4, 0)

    def _feed(self, frame):
        rt = self.rt
        for pcm in self.resampler.resample(frame):
            with rt.lock, rt.buffer(pcm.to_ndarray().tobytes()) as buf:
                ptr = rt.call("session_push", self.session, buf[0], pcm.samples)
                self.transcript.update(json.loads(rt.string(ptr)))

    def push(self, block):
        import av
        frame = av.AudioFrame.from_ndarray(block.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = self.rate
        self._feed(frame)
        return self.transcript.preview

    def finish(self):
        self._feed(None)
        with self.rt.lock:
            ptr = self.rt.call("session_finish", self.session)
            self.transcript.update(json.loads(self.rt.string(ptr)))
        return self.transcript.text

    def close(self):
        if self.session:
            with self.rt.lock:
                self.rt.call("session_free", self.session)
            self.session = 0


def segments(path):
    """Decode uploaded audio in bounded chunks. Preserve word timecodes for video."""
    import av

    rt = runtime()
    converter = _resampler()
    with rt.lock, rt.buffer(STT_LANGUAGE.encode() + b"\0") as lang:
        handle = rt.checked("file_new", rt.model, lang[0], 4)
    rows = []

    def drain():
        while ptr := rt.call("file_next", handle):
            words = json.loads(rt.string(ptr))
            if words:
                rows.append((words[0]["start"], words[-1]["end"], join_words(words)))

    try:
        with Path(path).open("rb") as source, av.open(source, options={"protocol_whitelist": ""}) as audio:
            for frame in chain(audio.decode(audio=0), [None]):
                for pcm in converter.resample(frame):
                    with rt.lock, rt.buffer(pcm.to_ndarray().tobytes()) as buf:
                        rt.call("file_push", handle, buf[0], pcm.samples)
                        drain()
        with rt.lock:
            rt.call("file_finish", handle)
            drain()
    finally:
        with rt.lock:
            rt.call("file_free", handle)
    return tuple(rows)


if __name__ == "__main__":
    for name in DIGESTS:
        install_asset(name)
    runtime()
    print("TinyASR ready:", CACHE)
