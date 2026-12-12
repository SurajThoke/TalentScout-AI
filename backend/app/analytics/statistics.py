"""Sample operations shared by deterministic analytics."""


def ordered_unique(rows):
    ordered = sorted(rows, key=lambda row: row.posting_id)
    if len({row.posting_id for row in ordered}) != len(ordered):
        raise ValueError("Expected one canonical record per posting ID")
    return ordered


def percentage(numerator, population):
    return 100 * numerator / population if population else None


def percentile(sorted_values, fraction):
    """Linear interpolation at zero-based index (n - 1) * fraction."""
    if not sorted_values:
        return None
    position = (len(sorted_values) - 1) * fraction
    lower = int(position)
    left = sorted_values[lower]
    right = sorted_values[min(lower + 1, len(sorted_values) - 1)]
    return left + (right - left) * (position - lower)

