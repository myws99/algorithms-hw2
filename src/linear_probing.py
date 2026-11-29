"""A fixed-size, linearly probed hash table for string keys."""

from collections.abc import Iterator
from typing import Generic, TypeVar


_Value = TypeVar("_Value")


class _Tombstone:
    pass


_TOMBSTONE = _Tombstone()


class LinearProbingHashTable(Generic[_Value]):
    """Store key/value pairs in a fixed-size open-addressed table."""

    def __init__(self, bucket_count: int = 4093) -> None:
        if type(bucket_count) is not int:
            raise TypeError("bucket_count must be an integer")
        if bucket_count <= 0:
            raise ValueError("bucket_count must be positive")

        self._bucket_count = bucket_count
        self._slots: list[tuple[str, _Value] | _Tombstone | None] = [
            None
        ] * bucket_count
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
        index = self.hash_key(key)
        first_tombstone = None

        for _ in range(self._bucket_count):
            slot = self._slots[index]
            if slot is None:
                target = first_tombstone if first_tombstone is not None else index
                self._slots[target] = (key, value)
                self._size += 1
                return

            if isinstance(slot, _Tombstone):
                if first_tombstone is None:
                    first_tombstone = index
            elif slot[0] == key:
                self._slots[index] = (key, value)
                return

            index = (index + 1) % self._bucket_count

        if first_tombstone is not None:
            self._slots[first_tombstone] = (key, value)
            self._size += 1
            return

        raise OverflowError("hash table is full")

    def insert(self, key: str, value: _Value) -> None:
        """Compatibility alias for :meth:`put`."""
        self.put(key, value)

    def get(self, key: str) -> _Value | None:
        """Return the value for a key, or ``None`` when it is absent."""
        index = self.hash_key(key)

        for _ in range(self._bucket_count):
            slot = self._slots[index]
            if slot is None:
                return None
            if not isinstance(slot, _Tombstone) and slot[0] == key:
                return slot[1]
            index = (index + 1) % self._bucket_count

        return None

    def probe_indices(self, key: str) -> tuple[int, ...]:
        """Return the slots inspected when searching for a key."""
        index = self.hash_key(key)
        visited: list[int] = []

        for _ in range(self._bucket_count):
            visited.append(index)
            slot = self._slots[index]
            if slot is None:
                break
            if not isinstance(slot, _Tombstone) and slot[0] == key:
                break
            index = (index + 1) % self._bucket_count

        return tuple(visited)

    def delete(self, key: str) -> bool:
        """Remove a key and report whether it was present."""
        index = self.hash_key(key)

        for _ in range(self._bucket_count):
            slot = self._slots[index]
            if slot is None:
                return False
            if not isinstance(slot, _Tombstone) and slot[0] == key:
                self._slots[index] = _TOMBSTONE
                self._size -= 1
                return True
            index = (index + 1) % self._bucket_count

        return False

    def len(self) -> int:
        """Return the number of distinct keys stored."""
        return self._size

    def __len__(self) -> int:
        return self._size

    def iter_nonempty_buckets(
        self,
    ) -> Iterator[tuple[int, list[tuple[str, _Value]]]]:
        """Yield each occupied slot and its entry in bucket order."""
        for index, slot in enumerate(self._slots):
            if slot is not None and not isinstance(slot, _Tombstone):
                yield index, [slot]
