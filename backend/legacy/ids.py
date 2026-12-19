"""New ids for old rows (ADR 0025).

Every imported row gets a UUIDv7 made from the old row itself: the time part from its
`created_at` (a fixed time when it has none), the rest from SHA-256 of the old table and id. The
same export always gives the same ids, so a rehearsal and the cut-over agree, and the audit rows
that point at a row resolve to it. `IdMap` records each pairing; a row already in the map keeps
its id, which is how a later module's import reuses an id an audit row reserved first.
"""

import hashlib
from collections.abc import Iterable
from datetime import UTC, datetime
from uuid import UUID

from legacy.models import IdMap

# Rows with no usable creation time sort before everything real.
NO_TIME = datetime(2015, 1, 1, tzinfo=UTC)
_TAG = b"esgtech-legacy-id/1"


def make_id(table: str, legacy_id: object, created_at: datetime | None) -> UUID:
    when = created_at or NO_TIME
    ms = int(when.timestamp() * 1000)
    digest = hashlib.sha256(_TAG + f"\0{table}\0{legacy_id}".encode()).digest()
    rand = int.from_bytes(digest[:10]) >> 6  # 74 bits
    value = (ms & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76  # version 7
    value |= (rand >> 62) << 64  # 12 bits of rand_a
    value |= 0b10 << 62  # RFC 9562 variant
    value |= rand & ((1 << 62) - 1)  # 62 bits of rand_b
    return UUID(int=value)


class Ids:
    """The id map of one import run, loaded once and written back with `save`."""

    def __init__(self) -> None:
        self._known: dict[tuple[str, str], UUID] = {
            (m.source_table, m.legacy_id): m.new_id for m in IdMap.objects.all()
        }
        self._new: list[IdMap] = []

    def of(self, table: str, legacy_id: object, created_at: datetime | None = None) -> UUID:
        """The row's id, made and remembered on first sight."""
        key = (table, str(legacy_id))
        found = self._known.get(key)
        if found is None:
            found = make_id(table, legacy_id, created_at)
            self._known[key] = found
            self._new.append(IdMap(source_table=table, legacy_id=key[1], new_id=found))
        return found

    def alias(self, table: str, legacy_id: object, same_as: object) -> None:
        """Another old row that becomes the same new row. Not saved: the map holds one old row
        per new id, and each run derives the alias from the export again."""
        self._known[(table, str(legacy_id))] = self.of(table, same_as)

    def find(self, table: str, legacy_id: object) -> UUID | None:
        """The id of a row already seen, else None (an id that names nothing)."""
        if legacy_id is None:
            return None
        return self._known.get((table, str(legacy_id)))

    def find_any(self, tables: Iterable[str], legacy_id: object) -> UUID | None:
        for table in tables:
            if (found := self.find(table, legacy_id)) is not None:
                return found
        return None

    def save(self) -> None:
        IdMap.objects.bulk_create(self._new, batch_size=5000, ignore_conflicts=True)
        self._new = []
