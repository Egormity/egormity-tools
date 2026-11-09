"""Local Faster Whisper recognition, with JSON events sent only to the overlay."""
import argparse
import json
import logging
import queue
import signal
import sys
import time

import numpy as np
from faster_whisper import WhisperModel

from capture import PlaybackCapture
from config import preferences
from segments import Utterances


def emit(kind, **values):
    print(json.dumps({"type": kind, **values}, ensure_ascii=False), flush=True)


def transcribe(model, audio, language):
    segments, _ = model.transcribe(
        audio, language=None if language == "auto" else language,
        task="transcribe", beam_size=3, temperature=0,
        condition_on_previous_text=False, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350, "speech_pad_ms": 180})
    return "".join(segment.text for segment in segments).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Transcribe a test file, then exit; does not capture audio")
    args = parser.parse_args()
    config = preferences()
    logging.getLogger("faster_whisper").setLevel(logging.ERROR)
    emit("status", text="Loading speech model…")
    model = WhisperModel(config["model"], device="cuda", compute_type="int8_float16",
                         cpu_threads=4, num_workers=1, local_files_only=True)
    # Initialize CUDA kernels and VAD before capture so a cold start cannot
    # build an audio backlog and discard the first spoken words.
    silence = np.zeros(16000, dtype=np.float32)
    list(model.transcribe(silence, language="ja", beam_size=1,
                          condition_on_previous_text=False, vad_filter=False)[0])
    transcribe(model, silence, config["language"])
    emit("ready", device="cuda", model=config["model"])
    if args.file:
        started = time.monotonic()
        emit("caption", text=transcribe(model, args.file, config["language"]), final=True,
             seconds=round(time.monotonic() - started, 2))
        return

    def status(count):
        emit("status", text="Listening to computer audio" if count else "Waiting for an audio output…",
             outputs=count)

    capture = PlaybackCapture(status)
    utterances = Utterances()
    capture.start()
    try:
        while True:
            try:
                item = capture.frames.get(timeout=1)
            except queue.Empty:
                if not capture.thread.is_alive():
                    raise RuntimeError("Audio capture stopped")
                continue
            if isinstance(item, Exception):
                raise item
            timestamp, frame = item
            if time.monotonic() - timestamp > 2.5:
                utterances.reset()
                continue
            task = utterances.feed(frame)
            if task is not None:
                audio, final = task
                text = transcribe(model, audio, config["language"])
                emit("caption", text=text, final=final)
    finally:
        capture.close()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        main()
    except Exception as error:
        emit("error", text=str(error))
        sys.exit(1)
