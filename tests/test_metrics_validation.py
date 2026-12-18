import unittest
import numpy as np
from gestbot.evaluation.metrics import confusion, classification_report


class ClassificationValidationTests(unittest.TestCase):
    def test_invalid_labels_do_not_silently_enter_confusion_matrix(self):
        for truth, pred in (([0, 1], [0]), ([-1], [0]), ([0], [3]), ([0.5], [1]), ([np.nan], [1]), ([[0]], [[1]])):
            with self.subTest(truth=truth, pred=pred), self.assertRaises(ValueError):
                confusion(truth, pred, 3)

    def test_repeated_pairs_are_counted_and_empty_input_is_valid(self):
        np.testing.assert_array_equal(confusion([0, 0, 1], [1, 1, 1], 2), [[0, 2], [0, 1]])
        self.assertEqual(classification_report([], [], ["a", "b"])["n"], 0)
