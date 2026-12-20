"""Раздельные обучение и ранжирование. Модель работает только с кодами игр и оценками."""
from collections import defaultdict
import math
from random import Random
from time import monotonic


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def cosine(a, b):
    denom = math.sqrt(dot(a, a) * dot(b, b))
    return dot(a, b) / denom if denom else 0


def by_game(rows):
    # rows уже содержит по одной последней оценке на издание.
    values = defaultdict(list)
    for r in rows:
        values[r["player"], r["game"]].append(r["stars"])
    return {pair: sum(stars)/len(stars) for pair, stars in values.items()}


class Snapshot:
    """Факторизация разреженной матрицы на контрольном срезе. Обучение на старте демо."""
    def __init__(self, rows, dim=6, seed=20):
        self.votes = by_game(rows)
        self.dim = dim
        rng = Random(seed)

        def init():
            return [rng.uniform(-0.25, 0.25) for _ in range(dim)]

        pairs = sorted(self.votes)
        self.users = {key: init() for key in sorted({u for u, g in pairs})}
        self.games = {key: init() for key in sorted({g for u, g in pairs})}
        for _ in range(45):
            rng.shuffle(pairs)
            for u, g in pairs:
                p, q = self.users[u], self.games[g]
                error = (self.votes[u,g]-3)/2 - dot(p,q)
                for d, (x, y) in enumerate(zip(p,q)):
                    p[d] += 0.055*(error*y - 0.03*x)
                    q[d] += 0.055*(error*x - 0.03*y)

    def scores(self, player, history, candidates, deadline):
        profile = [0.0] * self.dim
        for (_, game), score in by_game(history).items():
            if game in self.games:
                for j, component in enumerate(self.games[game]):
                    profile[j] += (score - 3)*component
        weights = [(cosine(profile, v), u) for u, v in self.users.items() if u != player]
        neighbors = [(w,u) for w,u in sorted(weights, reverse=True) if w >= 0.15][:5]
        if not neighbors:
            return {}
        result = {}
        for game in candidates:
            if monotonic() > deadline:
                raise TimeoutError
            observations = [(w,self.votes[u,game]) for w,u in neighbors if (u,game) in self.votes]
            if not observations:
                return {}
            mean = sum(w*r for w,r in observations)/sum(w for w,r in observations)
            result[game] = min(1.0, max(0.0, (mean-1)/4))
        return result


def ranked(candidates, popularity, history, player, snapshot, *, enabled=True):
    """Входное множество допустимых игр не расширяется даже при отказе модели."""
    fixed = frozenset(candidates)
    if not fixed:
        return [], "empty"
    reason = "cold" if not history else "suspended"
    scores = {}
    if history and enabled:
        deadline = monotonic() + 0.5
        try:
            proposed = snapshot.scores(player, history, fixed, deadline)
            if monotonic() > deadline:
                raise TimeoutError
            if not proposed:
                reason = "sparse"
            elif set(proposed) != fixed or not all(type(x) in (int, float) and math.isfinite(x)
                                                  and 0 <= x <= 1 for x in proposed.values()):
                reason = "invalid"
            else:
                scores = proposed
                reason = "personal"
        except TimeoutError:
            reason = "timeout"
        except Exception:
            reason = "failure"
    return sorted(fixed, key=lambda g: (-scores.get(g,0), -popularity.get(g,0), g))[:10], reason
