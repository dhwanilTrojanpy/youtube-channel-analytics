"""Tests for the opening numbers read from a watch curve (tools/kpi_engine.py opening).
Run:  .venv/bin/python tests/test_opening_numbers.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import kpi_engine as K  # noqa: E402


def curve():
    # a 1000 s video: one point is 10 s. 3 in 10 leave between the first and second point, then one in 100 a point.
    return [[(i + 1) / 100, 1.0 if i == 0 else 0.7 - 0.01 * (i - 1)] for i in range(100)]


def test_share_at_uses_the_first_point_at_or_after_the_second():
    share, at, step = K.share_at(curve(), 1000, 30)
    assert (round(share, 2), at, step) == (0.69, 30, 10.0)
    share, at, _ = K.share_at(curve(), 1000, 85)
    assert (round(share, 2), at) == (0.63, 90)


def test_nothing_finer_than_one_step_and_nothing_past_the_end():
    assert K.share_at(curve(), 1000, 5)[1] == 10
    assert K.share_at(curve(), 1000, 5000)[1] == 1000
    assert K.share_at(curve(), 1234, 99)[1] == 99        # a point a fraction of a second short still counts


def test_steepest_drop_in_the_opening():
    drop, a, b = K.steepest_drop(curve(), 1000, until=120)
    assert (round(drop, 2), a, b) == (0.3, 10, 20)


def test_the_kpi_skill_has_the_step():
    assert "kpi_engine.py opening" in (ROOT / "skills/channel-kpis/SKILL.md").read_text()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name)
    print("all passed")
