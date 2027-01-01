
import math
from collections.abc import Iterable

SIZE, QUESTIONS = 18, 50
TEST = 20
STUDENT_ALPHA, STUDENT_GAMMA = 0.18, 1.0
TEACHER_ALPHA, TEACHER_GAMMA = 0.12, 0.9
MISS_COST = 0.05


def exploration_rate(episode: int) -> float:
    return max(0.05, 0.32 * math.exp(-episode / 75))


def forecast_probability(hits: float, checks: float) -> float:
    return (hits + 1) / (checks + 2)


def confidence_signal(success: float, noise: float) -> float:
    return min(1.0, max(0.0, success + noise))


def student_reward(before: int, after: int) -> int:
    return after - before


def discounted_return(rewards: Iterable[float]) -> float:
    return sum(TEACHER_GAMMA**t * r for t, r in enumerate(rewards))


def teacher_reward(hits: int, attempts: int, miss_cost: float = MISS_COST) -> float:
    return hits - miss_cost * (attempts - hits)


ACTIONS = ("Самостоятельно", "Телефон")
STRATEGIES = ("По прогнозу", "Давность проверки", "Число проверок")


def choose(q, allowed, rng, epsilon):
    if epsilon and rng.random() < epsilon:
        return rng.choice(allowed)
    best = max(q[i] for i in allowed)
    return rng.choice([i for i in allowed if q[i] == best])


def update(
    table: dict,
    state,
    action: int,
    reward: float,
    future: float,
    width: int,
    alpha: float,
    gamma: float,
) -> None:
    """One Q-learning step. The caller supplies zero future value at termination."""
    row = table.setdefault(state, [0.0] * width)
    row[action] += alpha * (reward + gamma * future - row[action])


def average(samples):
    return tuple(sum(col) / len(col) for col in zip(*samples))
