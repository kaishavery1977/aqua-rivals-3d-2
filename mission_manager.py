"""Objective tracking for one player in one level.

A MissionManager is built from a level's ``targets`` dict and reads progress
straight from the Player object, so there is a single source of truth for
every number shown on the HUD and on the results screen.
"""

# key -> (label, player attribute, counter field)
# "computed" entries are read through a function instead of a plain counter.
OBJECTIVES = {
    "collect":   ("Catch {n} fish",            "fish_caught"),
    "earn":      ("Earn {n} coins",            "coins_earned"),
    "rare":      ("Catch {n} rare fish",       "rare_caught"),
    "legendary": ("Catch {n} legendary fish",  "legendary_caught"),
    "grow":      ("Grow {n} fish",             "grown_count"),
    "feed":      ("Feed {n} fish",             "fed_count"),
    "own":       ("Own {n} fish",              None),
    "own_rare":  ("Own {n} rare+ fish",        None),
    "happiness": ("Reach {n}% happiness",      None),
}


def compute_value(player, key):
    """Current value of a mission counter for this player."""
    if key == "own":
        return len(player.owned)
    if key == "own_rare":
        return sum(1 for f in player.owned if f.spec["rarity"] in ("rare", "legendary"))
    if key == "happiness":
        return int(player.happiness)
    field = OBJECTIVES[key][1]
    return getattr(player, field)


class Objective:
    def __init__(self, key, target):
        self.key = key
        self.target = int(target)
        label = OBJECTIVES[key][0]
        self.label = label.replace("{n}", str(self.target))
        self.done = False
        self.claimed = False
        self.value = 0

    @property
    def fraction(self):
        if self.target <= 0:
            return 1.0
        return max(0.0, min(1.0, self.value / float(self.target)))

    def short(self):
        if self.key == "happiness":
            return "%d%% happy" % self.value
        return "%d/%d" % (min(self.value, self.target), self.target)


class MissionManager:
    def __init__(self, player, level):
        self.player = player
        self.level = level
        # preserve the designer's order so the HUD always reads consistently
        self.objectives = [Objective(k, v) for k, v in level["targets"].items()]
        self.just_completed = []

    # ------------------------------------------------------------------
    def update(self):
        """Refresh counters. Returns list of objectives completed this tick."""
        newly = []
        for obj in self.objectives:
            obj.value = compute_value(self.player, obj.key)
            if not obj.done and obj.value >= obj.target:
                obj.done = True
                newly.append(obj)
        self.just_completed = newly
        return newly

    @property
    def completed(self):
        return sum(1 for o in self.objectives if o.done)

    @property
    def total(self):
        return len(self.objectives)

    @property
    def all_done(self):
        return all(o.done for o in self.objectives)

    def completion_ratio(self):
        return self.completed / float(max(1, self.total))

    def to_dict(self):
        return {
            "done": self.completed,
            "total": self.total,
            "all": self.all_done,
            "lines": [(o.label, o.done, o.short()) for o in self.objectives],
        }
