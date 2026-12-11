"""Scoring, winner detection and reward bookkeeping for a finished level."""

import level_manager
import settings


def determine_winner(p1, p2):
    """Competitive rule: most objectives first, then highest score."""
    d1 = p1.mission.completed if p1.mission else 0
    d2 = p2.mission.completed if p2.mission else 0
    if d1 != d2:
        return 1 if d1 > d2 else 2
    if p1.score != p2.score:
        return 1 if p1.score > p2.score else 2
    return 0


def winner_label(winner, opponent_is_ai=False):
    if winner == 0:
        return "DRAW"
    if winner == 2 and opponent_is_ai:
        return "AI WINS"
    return "PLAYER %d WINS" % winner


class MatchResult:
    """Everything the results screen needs after a level ends."""

    def __init__(self, level, p1, p2, reason="time"):
        self.level = level
        self.reason = reason              # "objectives" or "time"
        self.p1, self.p2 = p1, p2
        self.winner = determine_winner(p1, p2)
        self.stars = 0
        self.new_best = {1: False, 2: False}
        self.total_stars_before = 0

    def apply(self, save):
        """Award win bonuses, save stars / best scores / unlocks. Returns summary."""
        self.total_stars_before = level_manager.total_stars(save)
        versus_ai = bool(getattr(self.p2, "is_ai", False))
        human_won = self.winner == 1 if versus_ai else self.winner in (1, 2)
        if self.winner in (1, 2):
            winner = self.p1 if self.winner == 1 else self.p2
            winner.add_score(settings.WIN_SCORE, silent=True)

        entry_id = str(self.level["id"])
        best = save.setdefault("best_scores", {}).setdefault(entry_id, {"p1": 0, "p2": 0})
        for pid, player in ((1, self.p1), (2, self.p2)):
            key = "p%d" % pid
            if player.score > int(best.get(key, 0)):
                best[key] = int(player.score)
                self.new_best[pid] = True

        best_score = self.p1.score if versus_ai else max(self.p1.score, self.p2.score)
        p1_mission = self.p1.mission
        p2_mission = self.p2.mission
        objectives = (p1_mission.completed if versus_ai and p1_mission else
                      max(p1_mission.completed if p1_mission else 0,
                          p2_mission.completed if p2_mission else 0))
        total_objectives = p1_mission.total if p1_mission else 1
        self.stars = (0 if versus_ai and not human_won else
                      level_manager.star_rating(
                          self.level, best_score, human_won, objectives,
                          max(1, total_objectives)))
        old_stars = int(save.setdefault("stars", {}).get(entry_id, 0))
        save["stars"][entry_id] = max(old_stars, self.stars)
        self.stars_gained = save["stars"][entry_id] - old_stars

        completed = save.setdefault("completed_levels", [])
        unlocked = save.setdefault("unlocked_levels", [1])
        if human_won and self.level["id"] not in completed:
            completed.append(self.level["id"])
        nxt = level_manager.next_level_id(self.level["id"])
        if human_won and nxt and nxt not in unlocked:
            unlocked.append(nxt)
            self.unlocked_next = nxt
        else:
            self.unlocked_next = None

        wins = save.setdefault("level_wins", {}).setdefault(entry_id, {"p1": 0, "p2": 0})
        key = "p%d" % self.winner if self.winner else None
        if key:
            wins[key] = int(wins.get(key, 0)) + 1

        save.setdefault("totals", {})
        save["totals"]["levels_played"] = int(save["totals"].get("levels_played", 0)) + 1

        # Newly discovered species are already recorded during play; this keeps
        # the list sorted and de-duplicated if a save was hand-edited.
        save["discoveries"] = sorted(set(save.get("discoveries", [])))
        save["unlocked_levels"] = sorted(set(save.get("unlocked_levels", [1])))
        save["completed_levels"] = sorted(set(save.get("completed_levels", [])))
        return {
            "winner": self.winner,
            "stars": save["stars"][entry_id],
            "stars_gained": self.stars_gained,
            "new_best": self.new_best,
            "unlocked": self.unlocked_next,
        }
