import unittest
from unittest.mock import Mock
from gestbot.communication.protocol import EventCode, MsgType, Status, encode
from gestbot.communication.link import ArduinoLink


class DevicePayloadTests(unittest.TestCase):
    def test_valid_crc_with_invalid_payload_does_not_interrupt_poll(self):
        transport = Mock()
        payload = bytes([1, 1, 0]) + (42).to_bytes(4, "little") + bytes([150, 0]) + bytes(4)
        transport.read.return_value = (
            encode(MsgType.RESULT, 0, b"x")
            + encode(MsgType.EVENT, 1, b"")
            + encode(MsgType.STATUS, 2, payload)
        )
        link = ArduinoLink(lambda: transport)
        link._t = transport
        result = link.poll()
        self.assertEqual(len(result), 1)
        self.assertIsInstance(result[0], Status)
        self.assertEqual(result[0].model_id, 42)
        self.assertEqual(link.stats.parse_errors[EventCode.BAD_PAYLOAD], 2)
