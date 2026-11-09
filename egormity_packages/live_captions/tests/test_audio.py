import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture import FRAME, RATE, output_devices
from segments import Utterances


class AudioTests(unittest.TestCase):
    def test_silence_never_requests_transcription(self):
        stream = Utterances()
        for _ in range(100):
            self.assertIsNone(stream.feed(np.zeros(FRAME, np.float32)))

    def test_partial_then_final_with_speech_onset_preserved(self):
        stream = Utterances()
        silence = np.zeros(FRAME, np.float32)
        speech = np.full(FRAME, 0.1, np.float32)
        for _ in range(3):
            stream.feed(silence)
        events = [event for _ in range(20) if (event := stream.feed(speech)) is not None]
        self.assertTrue(any(not final for _, final in events))
        events = [event for _ in range(6) if (event := stream.feed(silence)) is not None]
        self.assertEqual(len(events), 1)
        audio, final = events[0]
        self.assertTrue(final)
        self.assertEqual(len(audio), 29 * FRAME)
        np.testing.assert_array_equal(audio[3 * FRAME:23 * FRAME], np.tile(speech, 20))

    def test_continuous_audio_is_bounded(self):
        stream = Utterances()
        events = [event for _ in range(160)
                  if (event := stream.feed(np.full(FRAME, 0.1, np.float32))) is not None]
        self.assertEqual(sum(final for _, final in events), 2)
        self.assertTrue(all(len(audio) <= 8 * RATE for audio, _ in events))

    def test_device_discovery_excludes_microphones_and_duplicate_virtual_sinks(self):
        def node(serial, media_class, physical=False):
            props = {"object.serial": serial, "media.class": media_class, "node.name": str(serial)}
            if physical:
                props["device.id"] = serial
            return {"type": "PipeWire:Interface:Node", "info": {"props": props}}
        graph = [node(1, "Audio/Source", True), node(2, "Audio/Sink", True),
                 node(3, "Audio/Sink", True), node(4, "Audio/Sink")]
        with patch("capture.subprocess.check_output", return_value=json.dumps(graph)):
            self.assertEqual(set(output_devices()), {"2", "3"})


if __name__ == "__main__":
    unittest.main()
