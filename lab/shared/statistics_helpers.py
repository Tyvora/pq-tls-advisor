"""
Statistical analysis helpers for experiment results.
"""

import math


def compute_stats(values: list[float]) -> dict:
    """المتوسط، الوسيط، أقل قيمة، أعلى قيمة، والانحراف المعياري."""
    if not values:
        return {
            "count":    0,
            "avg":      None,
            "median":   None,
            "min":      None,
            "max":      None,
            "std_dev":  None,
        }

    n = len(values)
    sorted_v = sorted(values)
    avg = sum(sorted_v) / n
    median = sorted_v[n // 2] if n % 2 != 0 else (sorted_v[n // 2 - 1] + sorted_v[n // 2]) / 2
    # sample standard deviation (Bessel's correction, n-1); 0 for a single sample
    variance = sum((x - avg) ** 2 for x in sorted_v) / (n - 1) if n > 1 else 0.0
    std_dev = math.sqrt(variance)

    return {
        "count":   n,
        "avg":     round(avg, 3),
        "median":  round(median, 3),
        "min":     round(sorted_v[0], 3),
        "max":     round(sorted_v[-1], 3),
        "std_dev": round(std_dev, 3),
    }


def compute_full_stats(values: list[float], failures: int = 0) -> dict:
    """عدد الفشل والنسبة تاعتو"""
    total = len(values) + failures
    stats = compute_stats(values)
    stats["failures"]     = failures
    stats["total_runs"]   = total
    stats["failure_rate"] = round(failures / total, 4) if total > 0 else 0
    return stats
