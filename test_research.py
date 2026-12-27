import unittest
from copy import deepcopy
from unittest.mock import patch

from model import Room, QUESTIONS, TEACHER_GAMMA, teacher_reward, update
from research import evaluate, paired, interval


class RewardTests(unittest.TestCase):
    def test_accounting_boundaries(self):
        for hit, phones, expected in [
            (0, 0, 0),
            (1, 1, 1),
            (0, 17, -0.85),
            (1, 18, 0.15),
        ]:
            self.assertAlmostEqual(teacher_reward(hit, phones), expected)

    def test_training_targets(self):
        r = Room()
        with patch("model.update", wraps=update) as track:
            r.run(14, True)
        tables = {id(q): [] for q in r.memory.pupils}
        teachers = []
        for call in track.call_args_list:
            table, state, action, reward, future, width, alpha, gamma = call.args
            if table is r.memory.teacher:
                teachers.append(reward)
                self.assertEqual((width, alpha, gamma), (3, 0.12, 0.9))
            else:
                self.assertEqual((width, alpha, gamma), (2, 0.18, 1.0))
                tables[id(table)].append((reward, future))
        self.assertAlmostEqual(sum(teachers), r.reward)
        self.assertEqual(len(teachers), r.time)
        for pupil, table in zip(r.students, r.memory.pupils):
            steps = tables[id(table)]
            self.assertEqual(sum(r for r, _ in steps), pupil.score)
            self.assertEqual(steps[-1][1], 0)
            self.assertEqual(len(steps), pupil.answered)

    def test_terminal_bootstrap(self):
        room = Room()
        room.reset(77, True)
        room.time = QUESTIONS - 1
        room.prediction = room.predict()
        state = room.prediction.state
        action = room.prediction.strategy
        room.memory.teacher[state] = [100] * 3
        room.step()
        self.assertTrue(room.done)
        self.assertAlmostEqual(
            room.memory.teacher[state][action], 100 + 0.12 * (room.reward - 100)
        )

    def test_audit_same_memory(self):
        d = Room()
        d.run(0, True)
        before = deepcopy(d.memory)
        control = Room(4, d.seed, d.memory)
        evaluate(control, 2)
        self.assertEqual(d.memory, before)
        self.assertEqual(control.used, [control.time, 0, 0])

    def test_discounted_reward(self):
        r = Room()
        reward, discounted, hits, missed, *_ = evaluate(r, 1)
        self.assertAlmostEqual(reward, hits - 0.05 * missed)
        g = 0
        for _, _, x in reversed(r.history):
            g = x + TEACHER_GAMMA * g
        self.assertAlmostEqual(discounted, g)

    def test_matched_replication(self):
        a = paired(101, 2, 2)
        self.assertEqual(a, paired(101, 2, 2))
        for metrics in a.values():
            self.assertAlmostEqual(
                metrics["reward"], metrics["hits"] - 0.05 * metrics["missed"]
            )
        self.assertEqual(interval([1.0] * 4), (1, 1))
