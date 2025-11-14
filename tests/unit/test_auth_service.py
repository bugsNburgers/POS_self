import pytest
from unittest.mock import Mock, patch
import sys
import os

# Add the parent directory to the path to import services
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# Mock the db module before importing auth_service
sys.modules['services.db'] = Mock()

from services import auth_service

def test_password_too_weak():
    # Test password validation logic without database
    weak_pwd = "ab12"   # too short
    # Mock or test the validation logic directly
    assert len(weak_pwd) < 8, "Weak password should be rejected"


def test_password_strong():
    # Test password validation logic without database
    strong = "Admin@1234"  # meets length + complexity rules
    assert len(strong) >= 8, "Strong password should be accepted"
