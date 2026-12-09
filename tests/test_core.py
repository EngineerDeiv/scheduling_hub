import pytest

from scheduling_hub.core.branches import is_source
from scheduling_hub.core.states import decide


@pytest.mark.parametrize(("ahead", "behind", "action"), [
    (0, 0, "skip"),
    (2, 0, "push"),
    (0, 3, "pull"),
    (2, 3, "diverged"),
])
def test_decide(ahead: int, behind: int, action: str) -> None:
    assert decide(ahead, behind) == action


@pytest.mark.parametrize(("branch", "expected"), [
    ("main", True),
    ("notes/topic", True),
    ("test", False),
    ("prod", False),
    ("rescue/notes/topic-2026-12-08", False),
])
def test_source_branch(branch: str, expected: bool) -> None:
    assert is_source(branch) is expected
