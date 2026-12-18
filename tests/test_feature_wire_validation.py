import unittest
import numpy as np
from gestbot.communication.protocol import FrameParser, encode_features


class FeatureWireValidationTests(unittest.TestCase):
    def test_invalid_quantized_values_are_not_wrapped_or_truncated(self):
        for value in (128, -129, 1.5, "7"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                encode_features(0, [value] + [0] * 41)

    def test_signed_int8_boundaries_round_trip(self):
        values = np.array([-128, 127] + [0] * 40, dtype=np.int8)
        frame, = FrameParser().feed(encode_features(3, values))
        np.testing.assert_array_equal(np.frombuffer(frame.payload, dtype=np.int8), values)
