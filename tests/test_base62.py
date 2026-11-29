import unittest

from src.base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_encode_zero_and_alphabet_boundaries(self):
        expected = {
            0: "0",
            9: "9",
            10: "a",
            35: "z",
            36: "A",
            61: "Z",
            62: "10",
            3843: "ZZ",
        }
        for number, encoded in expected.items():
            with self.subTest(number=number):
                self.assertEqual(encode(number), encoded)

    def test_decode_alphabet_boundaries(self):
        expected = {
            "0": 0,
            "9": 9,
            "a": 10,
            "z": 35,
            "A": 36,
            "Z": 61,
            "10": 62,
            "ZZ": 3843,
        }
        for encoded, number in expected.items():
            with self.subTest(encoded=encoded):
                self.assertEqual(decode(encoded), number)

    def test_round_trip_large_integer(self):
        number = 10**100 + 123456789
        self.assertEqual(decode(encode(number)), number)

    def test_encode_rejects_negative_numbers_and_non_integers(self):
        with self.assertRaises(ValueError):
            encode(-1)
        for value in (1.5, "1", True):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    encode(value)

    def test_decode_rejects_empty_and_invalid_input(self):
        for value in ("", "!", "0_"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    decode(value)
        with self.assertRaises(TypeError):
            decode(1)


if __name__ == "__main__":
    unittest.main()
