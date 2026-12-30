"""Checks on the data, the statistics and the numbers quoted in the README."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from run_analysis import device_interaction_p  # noqa: E402


@pytest.fixture(scope="module")
def sessions():
    return pd.read_csv(ROOT / "data" / "checkout_sessions.csv")


@pytest.fixture(scope="module")
def summary():
    return json.loads((ROOT / "outputs" / "summary.json").read_text())


def test_one_row_per_session(sessions):
    assert len(sessions) == 120_000
    assert sessions.session_id.is_unique
    assert set(sessions.variant) == {"control", "treatment"}


def test_funnel_steps_cannot_be_skipped(sessions):
    steps = ["added_to_cart", "started_checkout", "submitted_payment", "purchased"]
    for earlier, later in zip(steps, steps[1:]):
        assert (sessions[later] <= sessions[earlier]).all()


def test_order_value_exists_only_for_purchases(sessions):
    assert (sessions.order_value_usd.notna() == (sessions.purchased == 1)).all()


def test_summary_matches_the_data(sessions, summary):
    rate = 100 * sessions.groupby("variant").purchased.mean()
    assert summary["control_cvr_pct"] == round(rate["control"], 2)
    assert summary["treatment_cvr_pct"] == round(rate["treatment"], 2)
    assert summary["absolute_lift_pct_points"] == round(rate["treatment"] - rate["control"], 2)


def test_interaction_test_finds_a_real_difference():
    """Lift on desktop only: the test must notice."""
    rows = []
    for device, variant, buyers in [("desktop", "control", 100), ("desktop", "treatment", 300),
                                    ("mobile", "control", 100), ("mobile", "treatment", 100)]:
        rows += [{"device": device, "variant": variant, "purchased": int(i < buyers)} for i in range(1000)]
    assert device_interaction_p(pd.DataFrame(rows)) < 0.001


def test_interaction_result_is_the_one_reported(sessions, summary):
    assert round(device_interaction_p(sessions), 2) == summary["device_interaction_p"]


def test_readme_quotes_current_numbers(summary):
    readme = (ROOT / "README.md").read_text()
    low, high = summary["lift_95ci_pct_points"]
    for text in (f"{summary['control_cvr_pct']}%", f"{summary['treatment_cvr_pct']}%", f"[+{low}, +{high}] pts",
                 f"p = {summary['device_interaction_p']}", f"{summary['mobile_share_checkouts_over_2s_pct']}%"):
        assert text in readme, text
