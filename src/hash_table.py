"""A fixed-size, separately chained hash table for string keys."""

from typing import Generic, Iterator, TypeVar

from src.linear_probing import LinearProbingHashTable as LinearProbingHashTable


_Value = TypeVar("_Value")


class _Node(Generic[_Value]):
    __slots__ = ("key", "value", "next")

    def __init__(
        self, key: str, value: _Value, next_node: "_Node[_Value] | None" = None
    ) -> None:
        self.key = key
        self.value = value
        self.next = next_node


class HashTable(Generic[_Value]):
    """Store key/value pairs in a fixed number of linked-list buckets."""

    def __init__(self, bucket_count: int = 4093) -> None:
        if type(bucket_count) is not int:
            raise TypeError("bucket_count must be an integer")
        if bucket_count <= 0:
            raise ValueError("bucket_count must be positive")

        self._bucket_count = bucket_count
        self._buckets: list[_Node[_Value] | None] = [None] * bucket_count
        self._size = 0

    @property
    def bucket_count(self) -> int:
        return self._bucket_count

    def hash_key(self, key: str) -> int:
        """Return the Horner hash index for a string key."""
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        value = 0
        for character in key:
            value = (value * 31 + ord(character)) % self.bucket_count
        return value

    def put(self, key: str, value: _Value) -> None:
        """Insert a key or replace the value associated with an existing key."""
        bucket_index = self.hash_key(key)
        node = self._buckets[bucket_index]
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next

        self._buckets[bucket_index] = _Node(
            key, value, self._buckets[bucket_index]
        )
        self._size += 1

    def insert(self, key: str, value: _Value) -> None:
        """Compatibility alias for :meth:`put`."""
        self.put(key, value)

    def get(self, key: str) -> _Value | None:
        """Return the value for a key, or ``None`` when it is absent."""
        node = self._buckets[self.hash_key(key)]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return None

    def delete(self, key: str) -> bool:
        """Remove a key and report whether it was present."""
        bucket_index = self.hash_key(key)
        previous = None
        node = self._buckets[bucket_index]

        while node is not None:
            if node.key == key:
                if previous is None:
                    self._buckets[bucket_index] = node.next
                else:
                    previous.next = node.next
                self._size -= 1
                return True
            previous = node
            node = node.next
        return False

    def len(self) -> int:
        """Return the number of distinct keys stored."""
        return self._size

    def __len__(self) -> int:
        return self._size

    def iter_nonempty_buckets(
        self,
    ) -> Iterator[tuple[int, list[tuple[str, _Value]]]]:
        """Yield each nonempty bucket and its entries in chain order."""
        for bucket_index, head in enumerate(self._buckets):
            entries: list[tuple[str, _Value]] = []
            node = head
            while node is not None:
                entries.append((node.key, node.value))
                node = node.next
            if entries:
                yield bucket_index, entries
