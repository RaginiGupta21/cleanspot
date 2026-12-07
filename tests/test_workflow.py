import pytest

from services.status_workflow import can_transition, require_transition


@pytest.mark.parametrize("old,new,ok", [
    ("new", "verified", True), ("new", "rejected", True), ("verified", "resolved", True),
    ("resolved", "verified", True), ("rejected", "new", True),
    ("resolved", "rejected", False), ("rejected", "resolved", False), ("verified", "new", False),
    ("new", "new", False),
])
def test_transitions(old, new, ok):
    assert can_transition(old, new) is ok


def test_require_raises():
    with pytest.raises(ValueError):
        require_transition("rejected", "resolved")
