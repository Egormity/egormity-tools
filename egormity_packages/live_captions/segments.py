"""Bound live recognition latency while preserving the start of each utterance."""
from collections import deque

import numpy as np

from capture import RATE


class Utterances:
    def __init__(self):
        self.preroll = deque(maxlen=3)
        self.reset()

    def reset(self):
        self.audio = []
        self.samples = self.silent = self.since_preview = 0

    def feed(self, frame):
        voiced = float(np.sqrt(np.mean(frame ** 2))) > 0.003
        if not self.audio:
            if not voiced:
                self.preroll.append(frame)
                return None
            self.audio = list(self.preroll)
            self.samples = sum(len(part) for part in self.audio)
            self.preroll.clear()
        self.audio.append(frame)
        self.samples += len(frame)
        self.since_preview += len(frame)
        self.silent = 0 if voiced else self.silent + len(frame)
        final = self.silent >= RATE * 0.6 or self.samples >= RATE * 8
        if final or (self.samples >= RATE and self.since_preview >= RATE * 1.4):
            result = np.concatenate(self.audio)
            self.since_preview = 0
            if final:
                self.reset()
            return result, final
        return None
