import numpy as np
import pandas as pd
import pytest

from analytics import priority
from config import settings


def test_components_known_values():
    c = priority.components([4, 4], [0, 0], net_feedback=5)
    assert c["severity"] == pytest.approx(1.0)
    assert c["recency"] == pytest.approx(1.0)
    assert c["feedback"] == pytest.approx(1.0)
    assert 0 < c["frequency"] < 1


def test_recency_half_life():
    c = priority.components([2], [settings.RECENCY_HALF_LIFE_DAYS], 0)
    assert c["recency"] == pytest.approx(0.5, abs=1e-6)


def test_frequency_log_damped_and_capped():
    few = priority.components([2] * 3, [1] * 3, 0)["frequency"]
    many = priority.components([2] * 50, [1] * 50, 0)["frequency"]
    assert few < many == 1.0


def test_feedback_clipped():
    assert priority.components([2], [1], -9)["feedback"] == 0.0
    assert priority.components([2], [1], 99)["feedback"] == 1.0


def test_old_reports_outside_window_do_not_count_for_frequency():
    assert priority.components([3, 3], [40, 50], 0)["frequency"] == 0.0


def test_weights_sum_to_one():
    assert sum(settings.WEIGHTS.values()) == pytest.approx(1.0)


def test_score_monotonic_in_severity():
    lo = priority.score_location([1, 1, 1], [1, 2, 3], 0, 3, 1)["score"]
    hi = priority.score_location([4, 4, 4], [1, 2, 3], 0, 3, 1)["score"]
    assert hi > lo


def test_confidence_levels():
    assert priority.confidence(1, 0) == "Low"
    assert priority.confidence(2, 0) == "Low"
    assert priority.confidence(3, 0) == "Medium"
    assert priority.confidence(3, 1) == "High"
    assert priority.confidence(2, 1) == "Medium"


def test_single_unverified_report_can_never_be_critical():
    res = priority.score_location([4], [0], 10, 1, 0)     # maxes everything out
    assert res["score"] >= 55
    assert res["level"] != "Critical" and res["confidence"] == "Low"
    assert "Held below Critical" in res["explanation"]


def test_strong_evidence_can_be_critical():
    res = priority.score_location([4] * 12, [0.1] * 12, 8, 6, 4)
    assert res["level"] == "Critical" and res["confidence"] == "High"


@pytest.mark.parametrize("score,conf,expected", [
    (80, "High", "Critical"), (75, "High", "Critical"), (74.9, "High", "High"), (55, "Low", "High"),
    (40, "Low", "Medium"), (10, "High", "Low"), (90, "Low", "High")])
def test_level_thresholds(score, conf, expected):
    assert priority.level_for(score, conf)[0] == expected


def test_explanation_mentions_no_authority_action():
    text = priority.score_location([3, 4], [1, 2], 2, 2, 1)["explanation"].lower()
    assert "authority" not in text and "action" not in text


def test_sensitivity_stable_for_clear_ranking():
    rng = np.random.default_rng(0)
    base = rng.uniform(0.1, 0.9, 12)
    ranked = pd.DataFrame({"severity_c": base, "frequency_c": base * 0.9, "recency_c": base * 0.8, "feedback_c": base * 0.7})
    s = priority.weight_sensitivity(ranked)
    assert len(s) == 8 and (s["spearman"] > 0.95).all()
