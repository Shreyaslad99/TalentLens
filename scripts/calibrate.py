from scripts.evaluate import (
    evaluate_csv,
    main,
    precision_at_n,
    spearman_correlation,
    suggest_thresholds,
)

__all__ = [
    "evaluate_csv",
    "main",
    "precision_at_n",
    "spearman_correlation",
    "suggest_thresholds",
]

if __name__ == "__main__":
    main()
