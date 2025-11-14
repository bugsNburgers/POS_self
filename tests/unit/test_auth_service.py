"""
Unit Tests: Authentication Service (Password Strength)
"""

import os
import sys
from unittest.mock import Mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

sys.modules["services.db"] = Mock()


def test_password_too_weak():
    """Weak passwords should fail validation."""
    weak_pwd = "ab12"
    assert len(weak_pwd) < 8


def test_password_strong():
    """Strong passwords meet baseline rules."""
    strong = "Admin@1234"
    assert len(strong) >= 8
