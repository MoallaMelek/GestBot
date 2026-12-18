import socket
import threading
import time
import unittest
from unittest.mock import Mock

from gestbot.communication.video_stream import HEADER, MAGIC, MAX_JPEG, LatestFrame, recv_frame, send_frame


class VideoFrameTests(unittest.TestCase):
    def test_invalid_send_is_rejected_before_writing(self):
        sock = Mock()
        for timestamp, payload in ((0.0, b""), (0.0, b"x" * (MAX_JPEG + 1)), (float("nan"), b"x")):
            with self.subTest(timestamp=timestamp, size=len(payload)), self.assertRaises(ValueError):
                send_frame(sock, 1, timestamp, payload)
        sock.sendall.assert_not_called()

    def test_receiver_rejects_invalid_header_before_waiting_for_payload(self):
        for timestamp, size in ((0.0, 0), (0.0, MAX_JPEG + 1), (float("inf"), 1)):
            with self.subTest(timestamp=timestamp, size=size):
                left, right = socket.socketpair()
                with left, right:
                    right.settimeout(0.25)
                    left.sendall(HEADER.pack(MAGIC, 7, timestamp, size))
                    with self.assertRaises(ValueError):
                        recv_frame(right)

    def test_valid_frame_round_trip(self):
        left, right = socket.socketpair()
        with left, right:
            send_frame(left, 7, 1.25, b"jpeg")
            self.assertEqual(recv_frame(right), (7, 1.25, b"jpeg"))


class LatestFrameTests(unittest.TestCase):
    def test_spurious_wakeup_does_not_finish_a_pending_read(self):
        latest = LatestFrame()
        started = threading.Event()
        seen = []
        def reader():
            started.set()
            seen.append(latest.get(timeout=0.5))
        worker = threading.Thread(target=reader)
        worker.start()
        self.assertTrue(started.wait(0.2))
        # Notify without any frame, then publish a real item.
        for _ in range(3):
            with latest._cv:
                latest._cv.notify_all()
            time.sleep(0.01)
        latest.put("frame")
        worker.join(1.0)
        self.assertEqual(seen, ["frame"])

    def test_latest_overwrites_unconsumed_frame(self):
        latest = LatestFrame()
        latest.put("old")
        latest.put("new")
        self.assertEqual(latest.get(timeout=0), "new")
        self.assertEqual((latest.received, latest.dropped), (2, 1))
        self.assertIsNone(latest.get(timeout=0))
