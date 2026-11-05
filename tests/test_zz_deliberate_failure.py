"""THROWAWAY: proves CI goes red on a failing test. Never merge."""


def test_deliberate_failure():
    assert 1 == 2, "deliberate failure to check that CI goes red"
