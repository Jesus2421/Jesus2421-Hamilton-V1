import unittest

from core.config import IDLE_TIMEOUT_SECONDS
from core.hibernation import idle_timeout_elapsed


class InactivityTimeoutTests(unittest.TestCase):
    def test_timeout_triggers_at_five_minutes_not_before(self) -> None:
        self.assertFalse(idle_timeout_elapsed(0.0, IDLE_TIMEOUT_SECONDS - 0.1, IDLE_TIMEOUT_SECONDS))
        self.assertTrue(idle_timeout_elapsed(0.0, IDLE_TIMEOUT_SECONDS, IDLE_TIMEOUT_SECONDS))


if __name__ == "__main__":
    unittest.main()
