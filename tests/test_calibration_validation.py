import unittest
import numpy as np
from gestbot.vision.calibration import infer_mirrored


def hand(direction):
    points = np.zeros((21, 2))
    points[9, 1] = 10
    points[8, 0] = 10 * direction
    return points


class CalibrationValidationTests(unittest.TestCase):
    def test_bad_landmarks_cannot_vote_for_a_mirror_direction(self):
        degenerate = np.zeros((21, 2))
        degenerate[8, 0] = 10
        mirrored, info = infer_mirrored([degenerate, np.zeros((3, 2)), np.full((21, 2), np.nan), hand(1)])
        self.assertIsNone(mirrored)
        self.assertEqual(info["n_votes"], 1)

    def test_consistent_valid_votes_still_determine_mirror(self):
        self.assertIs(infer_mirrored([hand(1)] * 5)[0], True)
        self.assertIs(infer_mirrored([hand(-1)] * 5)[0], False)

    def test_zero_required_votes_is_invalid(self):
        with self.assertRaises(ValueError):
            infer_mirrored([], min_votes=0)
