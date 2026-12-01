"""Operational endpoint helpers; apply only to validated clinical annotations."""

from .dataset import CORE_RUBRIC_IDS, ERROR_FLAGS

THRESHOLDS = (7, 8, 9)
PRIMARY_THRESHOLD = 8
MINIMUM_IDS = ("diagnosis", "definitive_management", "safety")


def response_pass(scores: dict[str, int], flags: dict[str, bool],
                  threshold: int = PRIMARY_THRESHOLD) -> bool:
    """Compute a response decision; does not create clinical annotations."""
    if type(threshold) is not int or threshold not in THRESHOLDS:
        raise ValueError("Threshold must be 7, 8 or 9")
    if (len(scores) != 5 or not CORE_RUBRIC_IDS <= set(scores)
            or any(type(v) is not int or not 0 <= v <= 2 for v in scores.values())):
        raise ValueError("Expected five valid rubric scores including core criteria")
    if set(flags) != ERROR_FLAGS or any(type(v) is not bool for v in flags.values()):
        raise ValueError("Expected all three explicitly reviewed boolean flags")
    if flags["critical_safety_error"] and scores["safety"] != 0:
        raise ValueError("Critical safety error requires safety score zero")
    return (sum(scores.values()) >= threshold
            and all(scores[k] >= 1 for k in MINIMUM_IDS)
            and not any(flags.values()))


def triplet_status(members: dict[str, bool | None]) -> str:
    """One planned matched triplet; None is missing, not a negative review."""
    if set(members) != {"A", "B", "C"} or any(
            v is not None and type(v) is not bool for v in members.values()):
        raise ValueError("Expected A/B/C decisions, each boolean or None")
    if any(v is False for v in members.values()):
        return "FAIL"
    if all(v is True for v in members.values()):
        return "PASS"
    return "UNRESOLVED"
