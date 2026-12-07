import importlib.util
import pathlib
import sys
import unittest

path = pathlib.Path(__file__).resolve().parents[1] / "custom_components/rusbridge/signals.py"
spec = importlib.util.spec_from_file_location("signals", path)
signals = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = signals
spec.loader.exec_module(signals)

class SignalTests(unittest.TestCase):
    def test_roundtrip(self):
        for medium, frequency in (("ir", 38000), ("rf", 433920000)):
            signal = signals.Signal.make(medium, frequency, [500, -1000, 500, -500])
            self.assertEqual(signal, signals.Signal.from_dict(signal.as_dict()))

    def test_invalid(self):
        for timings in ([0, -100], [-100, 100], [100, 100], [100001, -100], [100, -100] * 257):
            with self.assertRaises(ValueError):
                signals.Signal.make("rf", 433920000, timings)
