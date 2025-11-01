import os, sys
# ensure we can import services
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from services import cart_service


def test_add_to_session_cart_function_exists():
    """Check if add_to_session_cart function is defined in cart_service"""
    assert hasattr(cart_service, "add_to_session_cart")
