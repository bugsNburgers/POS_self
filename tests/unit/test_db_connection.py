"""
Unit Test: Fake DB Execute
"""


def test_fake_db_execute_returns_1():
    """Ensure FakeDB returns 1 on execute call."""

    class FakeDB:  # pylint: disable=too-few-public-methods
        """Fake DB that always returns 1."""

        def execute(self, query, args=None):
            """Return success code 1."""
            # Parameters intentionally unused in mock
            del query, args
            return 1

    db = FakeDB()
    assert db.execute("TEST") == 1
