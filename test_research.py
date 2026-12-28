import unittest
from copy import deepcopy
from unittest.mock import patch

from model import QUESTIONS, TEACHER_GAMMA, Room, teacher_reward, update
from research import evaluate, interval, paired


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
            table, _, _, reward, future, width, alpha, gamma = call.args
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

    def test_mass_exit_and_terminal_values(self):
        from model import MISS_COST, SIZE

        room = Room()
        room.reset(3, True)
        room.respond = lambda i, state: 1
        with patch("model.update", wraps=update) as track:
            while not room.done:
                active = len(room.active)
                old = room.reward
                track.reset_mock()
                room.step()
                self.assertAlmostEqual(room.reward - old, 1 - MISS_COST * (active - 1))
                self.assertGreater(room.reward, old)
                pupil = room.students[room.last[0]]
                if pupil.status == "Удалён":
                    table = room.memory.pupils[room.last[0]]
                    (call,) = [c for c in track.call_args_list if c.args[0] is table]
                    self.assertEqual(call.args[3:5], (-(pupil.answered - 2), 0.0))
        self.assertEqual(track.call_args.args[4], 0)
        self.assertEqual(room.hits, room.time)
        self.assertEqual(room.time, 2 * SIZE)
        self.assertIsNone(room.prediction)
        self.assertFalse(room.active)
        self.assertEqual(room.metrics()[:2], (0, 100))

    def test_unchecked_identities_and_aggregate_feedback(self):
        # The same checked outcome and same count yield exactly the same teacher update.
        def one_step(index, cost):
            r = Room(miss_cost=cost)
            r.reset(0, True)
            target = r.prediction.target
            r.respond = lambda i, state: int(i == (target + index) % 18) if index else 0
            r.step()
            self.assertEqual(sum(v[1] for v in r.memory.counts.values()), 1)
            return r.memory.teacher, r.memory.counts, r.reward

        one = one_step(1, 0.05)
        self.assertEqual(one, one_step(2, 0.05))
        zero = one_step(0, 0.05)
        self.assertEqual(one[1], zero[1])
        self.assertNotEqual(one[0], zero[0])
        self.assertAlmostEqual(one[2] - zero[2], -0.05)
        self.assertEqual(one_step(1, 0), one_step(0, 0))

    def test_epsilon_and_ties_only_use_allowed_actions(self):
        from unittest.mock import Mock

        from model import choose

        rng = Mock()
        rng.choice.side_effect = lambda items: items[-1]
        scores = [2, 2, 1, 100]
        allowed = [0, 1, 2]
        self.assertEqual(choose(scores, allowed, rng, 0), 1)
        rng.random.assert_not_called()
        rng.choice.assert_called_once_with([0, 1])
        rng.random.return_value = 0.1
        self.assertEqual(choose(scores, allowed, rng, 0.1), 1)
        self.assertEqual(choose(scores, allowed, rng, 0.2), 2)
        rng.choice.assert_called_with(allowed)

    def test_paired_bootstrap_order_statistics(self):
        from random import Random

        from research import contrast

        rng = Random(1701)
        diff = [-7, -3, 0, 1, 4, 8, 11]
        n = len(diff)
        draws = sorted(
            sum(diff[int(n * rng.random())] for _ in range(n)) / n for _ in range(10000)
        )
        pairs = [
            {"D": {"reward": i + d}, "E": {"reward": i}} for i, d in enumerate(diff)
        ]
        self.assertEqual(contrast(pairs)[1], (draws[249], draws[9749]))
        self.assertIsNone(contrast(pairs[:1])[1])

    def test_cancel_during_evaluation(self):
        from unittest.mock import Mock

        from research import checkpoints

        cancel = Mock(side_effect=[None, InterruptedError()])
        capture = Mock()
        with (
            patch("model.Room.run", autospec=True, side_effect=Room.run) as run,
            self.assertRaises(InterruptedError),
        ):
            checkpoints(20, (0, 100), 50, check_cancel=cancel, capture=capture)
        self.assertEqual(run.call_count, 1)
        capture.assert_not_called()
