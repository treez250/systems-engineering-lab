"""Module 20 acceptance checks: a jitter buffer, RFC 3550 jitter, and (challenge) an adaptive buffer."""

import importlib.util
import sys
import unittest

from tests.support import ROOT

LAB = ROOT / "labs" / "20-voice"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab20_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


network = load("network")
experiment = load("experiment")
Packet = network.Packet


def jitter():
    return load("jitter")


class JitterBufferTest(unittest.TestCase):
    def test_plays_in_order_even_when_packets_arrive_out_of_order(self):
        buf = jitter().JitterBuffer(60)
        buf.push(Packet(1, 20), 45)
        buf.push(Packet(0, 0), 50)       # arrived second, still in time
        self.assertEqual(buf.play(60), ("audio", 0))
        self.assertEqual(buf.play(80), ("audio", 1))

    def test_missing_frames_are_concealed_not_skipped(self):
        buf = jitter().JitterBuffer(40)
        buf.push(Packet(0, 0), 10)
        self.assertEqual(buf.play(40), ("audio", 0))
        self.assertEqual(buf.play(60), ("concealed", 1))
        self.assertEqual(buf.stats, {"played": 1, "concealed": 1, "late": 0})

    def test_late_and_duplicate_packets(self):
        buf = jitter().JitterBuffer(40)
        buf.push(Packet(0, 0), 41)        # its play time (40) had passed
        buf.push(Packet(0, 0), 42)        # duplicate of the same packet
        buf.push(Packet(1, 20), 30)
        buf.push(Packet(1, 20), 31)
        self.assertEqual(buf.play(40), ("concealed", 0))
        self.assertEqual(buf.play(60), ("audio", 1))
        self.assertEqual(buf.stats, {"played": 1, "concealed": 1, "late": 1})

    def test_the_trade_off_on_a_mobile_network(self):
        arrivals = network.transmit(network.PROFILES["mobile 4G"], 60)
        small = experiment.play_call(jitter().JitterBuffer(40), arrivals)
        large = experiment.play_call(jitter().JitterBuffer(200), arrivals)
        self.assertGreater(small["missing"], 0.9, "40 ms is far below this network's delay")
        self.assertLess(large["missing"], 0.08)
        self.assertGreater(large["mos"], small["mos"] + 2)


class InterarrivalJitterTest(unittest.TestCase):
    def test_rfc_3550_formula(self):
        arrivals = [(10, Packet(0, 0)), (30, Packet(1, 20)), (66, Packet(2, 40)), (70, Packet(3, 60))]
        # D values: 0, 16, -16  ->  J: 0, 1, 1.9375
        self.assertAlmostEqual(jitter().interarrival_jitter(arrivals), 1.9375)

    def test_a_steady_network_has_almost_none(self):
        arrivals = network.transmit(network.PROFILES["office LAN"], 20)
        self.assertLess(jitter().interarrival_jitter(arrivals), 2)


class AdaptiveChallengeTest(unittest.TestCase):
    def test_close_to_the_best_fixed_buffer_on_every_network_without_being_told(self):
        mod = jitter()
        for name, profile in network.PROFILES.items():
            arrivals = network.transmit(profile, 60)
            best = max(experiment.play_call(mod.JitterBuffer(d), arrivals)["mos"] for d in (40, 80, 120, 200))
            adaptive = experiment.play_call(mod.AdaptiveJitterBuffer(), arrivals)
            with self.subTest(network=name):
                self.assertGreaterEqual(adaptive["mos"], best - 0.4)
                if name == "office LAN":
                    self.assertLessEqual(adaptive["delay"], 60, "keep delay low when the network is good")


if __name__ == "__main__":
    unittest.main()
