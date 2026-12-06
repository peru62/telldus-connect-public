import unittest
from test_local import load
AdaptivePolling = load('adaptive').AdaptivePolling
Metrics = load('metrics').Metrics

class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.metrics=Metrics()
        self.policy=AdaptivePolling('devices/list',120,self.metrics,lambda:self.now)
    def clean(self, seconds=1800):
        for _ in range(15):
            self.now+=seconds/15
            self.policy.observe(True)
    def test_steps_and_floor(self):
        for expected in (105,90,75,60,60):
            self.clean(); self.assertEqual(self.policy.interval,expected)
    def test_429_even_after_retry(self):
        self.clean(); self.metrics.record('devices/list',429,10); self.metrics.record('devices/list',200,10)
        self.assertEqual(self.policy.observe(True),210)
        self.clean(); self.assertEqual(self.policy.interval,210)
        self.assertGreater(self.policy.snapshot()['hold_remaining_seconds'],0)
    def test_other_endpoint_429_holds_learning(self):
        self.metrics.record('device/turnOn',429,10)
        self.policy.observe(True); self.clean()
        self.assertEqual(self.policy.interval,120)
    def test_failure_resets_window(self):
        self.now=1799; self.policy.observe(False); self.clean(1799)
        self.assertEqual(self.policy.interval,120)
    def test_gateway_fixed(self):
        p=AdaptivePolling('clients/list',300,self.metrics,lambda:self.now)
        self.metrics.record('clients/list',429,10)
        self.assertEqual(p.observe(True),300)
    def test_sensor_floor(self):
        self.policy=AdaptivePolling('sensors/list',120,self.metrics,lambda:self.now)
        for expected in (105,90,90):
            self.clean(); self.assertEqual(self.policy.interval,expected)
    def test_backoff_cap(self):
        for _ in range(3):
            self.metrics.record('devices/list',429,10); self.policy.observe(False)
        self.assertEqual(self.policy.interval,300)
    def test_requires_sample_count(self):
        self.now=1800; self.policy.observe(True)
        self.assertEqual(self.policy.interval,120)

    def test_learned_floor_converges(self):
        for _ in range(3): self.clean()
        self.assertEqual(self.policy.interval,75)
        self.metrics.record('devices/list',429,10)
        self.assertEqual(self.policy.observe(True),150)
        for _ in range(12): self.clean()
        self.assertEqual(self.policy.interval,90)
        self.assertEqual(self.policy.learned_minimum,90)
        self.assertEqual(self.policy.snapshot()['learned_minimum_seconds'],90)

    def test_restart_restores_floor_and_interval(self):
        for _ in range(3): self.clean()
        self.metrics.record('devices/list',429,10)
        self.policy.observe(True)
        state=self.policy.export_state()
        self.policy=AdaptivePolling('devices/list',120,Metrics(),lambda:self.now)
        self.assertTrue(self.policy.restore_state(state))
        self.assertEqual(self.policy.interval,150)
        self.assertEqual(self.policy.learned_minimum,90)
        for _ in range(12): self.clean()
        self.assertEqual(self.policy.interval,90)

    def test_invalid_stored_state(self):
        for data in (None, [], {}, {'learned_minimum':90,'interval':75},
                     {'learned_minimum':True,'interval':120},
                     {'learned_minimum':90,'interval':301},
                     {'learned_minimum':90,'interval':121}):
            self.assertFalse(self.policy.restore_state(data))
            self.assertEqual(self.policy.interval,120)
            self.assertEqual(self.policy.learned_minimum,60)

    def test_reprobe_after_seven_clean_days(self):
        self.policy.restore_state({'learned_minimum':90,'interval':90})
        for _ in range(5): self.clean()
        self.assertEqual(self.policy.interval,90)
        for _ in range(7*48): self.clean()
        self.assertEqual(self.policy.learned_minimum,75)
        self.assertEqual(self.policy.interval,75)
        self.metrics.record('devices/list',429,10)
        self.policy.observe(True)
        self.assertEqual(self.policy.learned_minimum,90)

    def test_other_endpoint_does_not_raise_floor(self):
        self.metrics.record('device/turnOff',429,10)
        self.policy.observe(True)
        self.assertEqual(self.policy.learned_minimum,60)

    def test_failure_resets_reprobe_window(self):
        self.policy.restore_state({'learned_minimum':90,'interval':90})
        for _ in range(5): self.clean()
        self.assertIsNotNone(self.policy.floor_clean_since)
        self.policy.observe(False)
        self.assertIsNone(self.policy.floor_clean_since)

    def test_gateway_ignores_stored_learning(self):
        p=AdaptivePolling('clients/list',300,self.metrics,lambda:self.now)
        self.assertFalse(p.restore_state({'learned_minimum':300,'interval':300}))
        self.assertEqual(p.interval,300)
