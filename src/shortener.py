"""In-memory URL shortening backed by custom hash tables."""

from collections.abc import Iterator
from urllib.parse import urlsplit

from src.base62 import encode
from src.hash_table import HashTable
from src.linear_probing import LinearProbingHashTable


_TableClass = type[HashTable[str]] | type[LinearProbingHashTable[str]]
_Table = HashTable[str] | LinearProbingHashTable[str]


class URLShortener:
    """Assign sequential base-62 codes to validated HTTP(S) URLs."""

    def __init__(self, table_class: _TableClass | None = None) -> None:
        if table_class is None:
            table_class = HashTable

        self._url_to_code: _Table = table_class()
        self._code_to_url: _Table = table_class()
        self._next_code = 0

    @property
    def bucket_count(self) -> int:
        """Return the fixed bucket count used for URL storage."""
        return self._url_to_code.bucket_count

    def shorten(self, url: str) -> str:
        """Return the existing or newly assigned code for a valid URL."""
        if not isinstance(url, str):
            raise TypeError("url must be a string")

        normalized_url = url.strip()
        self._validate_url(normalized_url)

        existing_code = self._url_to_code.get(normalized_url)
        if existing_code is not None:
            return existing_code

        code = encode(self._next_code)
        self._url_to_code.put(normalized_url, code)
        self._code_to_url.put(code, normalized_url)
        self._next_code += 1
        return code

    def expand(self, code: str) -> str:
        """Return the original URL for a code, raising KeyError if unknown."""
        url = self._code_to_url.get(code)
        if url is None:
            raise KeyError(code)
        return url

    def iter_url_codes(
        self,
    ) -> Iterator[tuple[int, list[tuple[str, str]]]]:
        """Yield nonempty URL table buckets and their URL/code entries."""
        return self._url_to_code.iter_nonempty_buckets()

    @staticmethod
    def _validate_url(url: str) -> None:
        if not url:
            raise ValueError("url must not be empty")
        if any(character.isspace() for character in url):
            raise ValueError("url must not contain whitespace")

        try:
            parsed_url = urlsplit(url)
            hostname = parsed_url.hostname
            parsed_url.port
        except ValueError as error:
            raise ValueError(f"invalid URL: {error}") from error

        if parsed_url.scheme.lower() not in ("http", "https"):
            raise ValueError("url must use the http or https scheme")
        if not hostname:
            raise ValueError("url must include a hostname")
