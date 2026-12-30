"""Offline synthetic Piper → TinyASR replay. Run with python -m scripts.benchmark_voice_replay."""
from __future__ import annotations

import argparse
from contextlib import nullcontext, redirect_stdout
import io
import json
import math
from pathlib import Path
import re
from statistics import median
import tempfile
from time import perf_counter
from unittest.mock import patch
import wave

import numpy as np
from scipy.io.wavfile import read

from voice import backends, stt, tinyasr

CASES = (
    "Который сейчас час?",
    "Покажи мои задачи.",
    "Не удаляй заметку.",
    "Напомни мне завтра купить молоко.",
    "Поставь напоминание на завтра. Хотя нет, на пятницу.",
)


def stats(samples):
    values = sorted(x for x in samples if x is not None)
    if not values:
        return {"count": 0, "median": None, "p95": None}
    return {"count": len(values), "median": round(median(values), 2),
            "p95": round(values[math.ceil(0.95 * len(values)) - 1], 2)}


def words(text):
    return re.findall(r"\w+", text.casefold().replace("ё", "е"))


def replay(audio, rate, expected, output):
    # Match the recorder's RMS boundaries. Audio time excludes compute and device latency.
    size = int(rate * 0.1)
    padding = math.ceil(backends.VOICE_SILENCE_DURATION_SECONDS + 1) * rate
    audio = np.pad(audio, (0, padding + (-len(audio) - padding) % size))
    blocks = audio.reshape(-1, size, 1)
    rms = np.sqrt(np.mean(np.square(blocks.astype("float32")), axis=(1, 2)))
    speech = np.flatnonzero(rms >= backends.VOICE_SILENCE_RMS)
    if not speech.size:
        raise ValueError("No speech above RMS threshold")
    start, end = int(speech[0]), int(speech[-1]) + 1
    consumed = 0
    first = None
    compute = 0.0
    stream = tinyasr.Stream(rate)
    push = stream.push

    def timed_push(block):
        nonlocal consumed, compute
        consumed += 1
        before = perf_counter()
        preview = push(block)
        compute += (perf_counter() - before) * 1000
        return preview

    def preview_ready(text):
        nonlocal first
        if first is None and text.strip():
            first = (consumed - start) * 100

    def feed(*, callback, blocksize, **kwargs):
        if blocksize != size:
            raise ValueError("Recorder block duration changed")
        for block in blocks:
            callback(block, size, None, None)
        return nullcontext()

    with patch.object(backends.sd, "InputStream", feed), patch.object(stt, "STT_BACKEND", "tinyasr"), \
            patch.object(tinyasr, "Stream", return_value=stream), patch.object(stream, "push", timed_push), \
            redirect_stdout(io.StringIO()):
        result = backends.SoundDeviceVoiceInputBackend().record(
            str(output), len(blocks) * 0.1 + 0.01, rate, partial_text_callback=preview_ready)
    return {
        "first_preview_audio_ms": first,
        "silence_ms": None if consumed < end else (consumed - end) * 100,
        "cutoff": consumed < end,
        "push_compute_ms": round(compute, 2),
        "finalize_ms": round(result.finalize_ms, 2),
        "exact": words(result.transcription.text) == words(expected),
    }


def run(model, repeats):
    from piper import PiperVoice

    if not tinyasr.cache_complete():
        raise ValueError("Install TinyASR before running this offline benchmark")
    before = perf_counter()
    tinyasr.runtime()
    init_ms = round((perf_counter() - before) * 1000, 2)
    voice = PiperVoice.load(str(model))
    groups = {"baseline": [], "short_queries": []}
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "source.wav"
        for index, phrase in enumerate(CASES):
            with wave.open(str(source), "wb") as file:
                voice.synthesize_wav(phrase, file)
            rate, audio = read(source)
            for trial in range(repeats):
                order = list(groups)
                if (trial + index) % 2:
                    order.reverse()
                for mode in order:
                    with patch.object(backends, "VOICE_EARLY_FAST_INTENT_ENABLED", mode == "short_queries"):
                        row = replay(audio, rate, phrase, Path(folder) / "out.wav")
                    groups[mode].append(dict(case=index, **row))
    return {
        "tinyasr_init_ms": init_ms, "tinyasr_revision": tinyasr.REVISION,
        "voice": model.name, "partial_enabled": backends.VOICE_PARTIAL_STT_ENABLED,
        "unique_phrases": len(CASES),
        "results": {mode: summarize(rows) for mode, rows in groups.items()},
    }


def summarize(rows):
    return {
        "samples": len(rows),
        "cutoffs": sum(row["cutoff"] for row in rows),
        "exact_matches": sum(row["exact"] for row in rows),
        "metrics": {key: stats([row[key] for row in rows]) for key in
                    ("first_preview_audio_ms", "silence_ms", "push_compute_ms", "finalize_ms")},
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="Local Piper .onnx voice")
    parser.add_argument("--repeats", type=int, default=3, choices=range(1, 31))
    args = parser.parse_args()
    print(json.dumps(run(args.model, args.repeats), indent=2))
