import unittest

from nurgle_recovery_lab.simulation import simulate_overwrite


class SimulationTests(unittest.TestCase):
    def test_same_seed_is_reproducible(self):
        a = simulate_overwrite(bytes(range(100)), 0.6, 1, 1234)
        b = simulate_overwrite(bytes(range(100)), 0.6, 1, 1234)
        self.assertEqual(a, b)

    def test_low_density_small_file_can_round_to_zero_writes(self):
        result = simulate_overwrite(b"123456789", 0.1, 0, 4)
        self.assertEqual(result["random_writes"], 0)
        self.assertEqual(result["data"], b"123456789")

    def test_extreme_header_rule_and_repeated_positions(self):
        data = bytes(range(65))
        result = simulate_overwrite(data, 0.6, 1, 9)
        self.assertEqual(result["random_writes"], 64 + int(65 * 0.6))
        self.assertLessEqual(result["unique_selected_positions"], len(data))
        self.assertEqual(result["input_size"], len(result["data"]))
        self.assertEqual(result["bytes_preserved"] + result["effectively_modified_bytes"], len(data))

    def test_header_mode_does_not_apply_at_64_bytes(self):
        result = simulate_overwrite(b"A" * 64, 0.1, 1, 7)
        self.assertEqual(result["random_writes"], int(64 * 0.1))

    def test_rejects_invalid_density(self):
        with self.assertRaises(ValueError):
            simulate_overwrite(b"data", float("nan"), 0, 1)


if __name__ == "__main__":
    unittest.main()
