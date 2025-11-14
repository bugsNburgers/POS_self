class FakeDB:
    def execute(self, q, args=None):
        return 1

def test_fake_db_execute_returns_1():
    db = FakeDB()
    result = db.execute("TEST")
    assert result == 1
