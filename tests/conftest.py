import pytest


@pytest.fixture(autouse=True)
def private_home(tmp_path_factory, monkeypatch):
    """Decision records and credentials live under the owner's home: no test may touch the real one.

    The home sits outside each test's `tmp_path`, which some tests use as the workspace. The
    decision records follow the account's home, not `$HOME`, so that lookup is replaced too.
    """
    import approval_queue

    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(approval_queue, "owner_home", lambda: home)
