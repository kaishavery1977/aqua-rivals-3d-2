"""Campaign helpers: the ten levels, unlocking and star ratings."""

import settings


def get_level(level_id):
    return settings.LEVEL_BY_ID.get(int(level_id))


def all_levels():
    return list(settings.LEVELS)


def unlocked(level_id, save):
    return int(level_id) in save.get("unlocked_levels", [1])


def mission_summary(level):
    """One-line description of a level's objectives (used on level cards)."""
    parts = []
    for key, target in level["targets"].items():
        label = settings_level_label(key, target)
        parts.append(label)
    return "  -  ".join(parts)


def settings_level_label(key, target):
    labels = {
        "collect": "catch %d fish",
        "earn": "earn %d coins",
        "rare": "catch %d rare",
        "legendary": "catch %d legendary",
        "grow": "grow %d fish",
        "feed": "feed %d fish",
        "own": "own %d fish",
        "own_rare": "own %d rare+",
        "happiness": "%d%% happiness",
    }
    return labels.get(key, key) % target


def star_rating(level, score, won, objectives_done, objectives_total):
    """0-3 stars. 3 = win every objective with a big score, 2 = win, 1 = progress."""
    if not won:
        return 1 if objectives_done >= max(1, objectives_total - 1) else 0
    three_star_score = level.get("stars", [0, 0])[1]
    if objectives_done >= objectives_total and score >= three_star_score:
        return 3
    two_star_score = level.get("stars", [0, 0])[0]
    if score >= two_star_score:
        return 2
    return 2 if objectives_done >= objectives_total else 1


def next_level_id(level_id):
    level_id = int(level_id)
    if level_id >= len(settings.LEVELS):
        return None
    return level_id + 1


def total_stars(save):
    return sum(int(v) for v in save.get("stars", {}).values())


def campaign_complete(save):
    completed = {str(v) for v in save.get("completed_levels", [])}
    return all(str(lv["id"]) in completed for lv in settings.LEVELS)
