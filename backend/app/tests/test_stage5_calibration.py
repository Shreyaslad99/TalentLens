import os
from scripts.evaluate import detect_runnable_tiers, evaluate_csv


def test_evaluate_script_metrics_and_runnable_tiers():
    csv_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "sample_labeled.csv")
    )
    tiers = detect_runnable_tiers()
    assert ("fake", "light") in tiers

    report = evaluate_csv(csv_path, backend="fake", tier="light", top_n=3)
    assert report["count"] == 6
    assert report["precision_at_n"] >= 0.66
    assert report["spearman_correlation"] >= 0.8
    assert 0.0 < report["suggested_partial_threshold"] < report["suggested_strong_threshold"] < 1.0
