"""Capture and mix playback monitors; never request a microphone or change routing."""
import json
import queue
import subprocess
import threading
import time

import numpy as np

RATE = 16000
FRAME = 1600


def output_devices():
    graph = json.loads(subprocess.check_output(["pw-dump"], text=True, timeout=5))
    sinks = [item["info"]["props"] for item in graph
             if item.get("type") == "PipeWire:Interface:Node"
             and item.get("info", {}).get("props", {}).get("media.class") == "Audio/Sink"]
    # Physical sinks avoid counting a virtual sink and its downstream sink twice.
    physical = [p for p in sinks if "device.id" in p]
    return {str(p["object.serial"]): p.get("node.description", p["node.name"])
            for p in physical or sinks}


class Monitor:
    def __init__(self, serial):
        self.frames = queue.Queue(maxsize=5)
        properties = json.dumps({"stream.capture.sink": True,
                                 "application.name": "Live Captions",
                                 "node.name": f"live-captions-monitor-{serial}"})
        self.process = subprocess.Popen(
            ["pw-record", "--raw", "--rate=16000", "--channels=1", "--format=f32",
             "--target", serial, "--properties", properties, "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        while data := self.process.stdout.read(FRAME * 4):
            if len(data) != FRAME * 4:
                break
            if self.frames.full():
                try:
                    self.frames.get_nowait()
                except queue.Empty:
                    pass
            self.frames.put(np.frombuffer(data, dtype=np.float32).copy())

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


class PlaybackCapture:
    def __init__(self, status):
        self.status = status
        self.frames = queue.Queue(maxsize=40)
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def _run(self):
        monitors = {}
        next_scan = 0
        try:
            while not self.stopped.is_set():
                started = time.monotonic()
                if started >= next_scan:
                    devices = output_devices()
                    for key in set(monitors) - devices.keys():
                        monitors.pop(key).close()
                    for key in devices.keys() - monitors.keys():
                        monitors[key] = Monitor(key)
                    dead = [key for key, monitor in monitors.items()
                            if monitor.process.poll() is not None]
                    for key in dead:
                        monitors.pop(key).close()
                    self.status(len(monitors))
                    next_scan = started + 2
                mixed = np.zeros(FRAME, dtype=np.float32)
                for monitor in monitors.values():
                    try:
                        mixed += monitor.frames.get_nowait()
                    except queue.Empty:
                        pass
                if self.frames.full():
                    self.frames.get_nowait()
                self.frames.put((started, np.clip(mixed, -1, 1)))
                self.stopped.wait(max(0, FRAME / RATE - (time.monotonic() - started)))
        except Exception as error:
            self.frames.put(error)
        finally:
            for monitor in monitors.values():
                monitor.close()

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=6)
