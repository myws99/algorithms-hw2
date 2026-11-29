import unittest
from unittest.mock import patch

from src.hash_table import HashTable, LinearProbingHashTable
from src.shortener import URLShortener


class URLShortenerTests(unittest.TestCase):
    table_class = HashTable

    def setUp(self):
        table_class_patcher = patch("src.shortener.HashTable", self.table_class)
        table_class_patcher.start()
        self.addCleanup(table_class_patcher.stop)

    def test_first_code_is_zero_and_counter_advances_for_new_urls(self):
        shortener = URLShortener()

        self.assertEqual(shortener.shorten("https://example.com/first"), "0")
        self.assertEqual(shortener.shorten("https://example.com/second"), "1")

    def test_reentering_the_same_url_returns_the_existing_code(self):
        shortener = URLShortener()
        url = "https://example.com/page"

        first_code = shortener.shorten(url)

        self.assertEqual(shortener.shorten(url), first_code)
        self.assertEqual(shortener.shorten("https://example.com/other"), "1")

    def test_expand_restores_the_original_url(self):
        shortener = URLShortener()
        url = "https://example.com/path?query=value#section"

        code = shortener.shorten(url)

        self.assertEqual(shortener.expand(code), url)

    def test_invalid_url_is_rejected_without_consuming_a_code(self):
        shortener = URLShortener()

        with self.assertRaises(ValueError):
            shortener.shorten("ftp://example.com/file")

        self.assertEqual(shortener.shorten("https://example.com"), "0")

    def test_expanding_an_unknown_code_raises_key_error(self):
        shortener = URLShortener()

        with self.assertRaises(KeyError):
            shortener.expand("missing")


class LinearProbingURLShortenerTests(URLShortenerTests):
    table_class = LinearProbingHashTable


if __name__ == "__main__":
    unittest.main()
