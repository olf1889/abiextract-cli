"""ABI loading plus selector and event-topic extraction."""

from __future__ import annotations

import json
from pathlib import Path

from .model import AbiEntry, EventTopic, SelectorRecord

_RATE = 136
_MASK = (1 << 64) - 1
_ROUND_CONSTANTS = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)
_ROTATIONS = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)


class AbiError(ValueError):
    """Raised when the ABI document cannot be interpreted."""


def _rotl(value: int, shift: int) -> int:
    shift %= 64
    if shift == 0:
        return value & _MASK
    return ((value << shift) | (value >> (64 - shift))) & _MASK


def _permute(state: list[int]) -> None:
    for constant in _ROUND_CONSTANTS:
        columns = [
            state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20]
            for x in range(5)
        ]
        delta = [columns[(x - 1) % 5] ^ _rotl(columns[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= delta[x]
        lanes = [0] * 25
        for x in range(5):
            for y in range(5):
                lanes[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(state[x + 5 * y], _ROTATIONS[x][y])
        for x in range(5):
            for y in range(5):
                current = lanes[x + 5 * y]
                mixed = (~lanes[(x + 1) % 5 + 5 * y] & _MASK) & lanes[(x + 2) % 5 + 5 * y]
                state[x + 5 * y] = current ^ mixed
        state[0] ^= constant


def keccak256(data: bytes) -> bytes:
    """Return the Keccak-256 digest of data (Ethereum flavour, not SHA3)."""
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % _RATE:
        padded.append(0x00)
    padded[-1] |= 0x80
    state = [0] * 25
    for offset in range(0, len(padded), _RATE):
        block = padded[offset:offset + _RATE]
        for index in range(_RATE // 8):
            state[index] ^= int.from_bytes(block[index * 8:index * 8 + 8], "little")
        _permute(state)
    digest = bytearray()
    while len(digest) < 32:
        for index in range(_RATE // 8):
            digest += state[index].to_bytes(8, "little")
        if len(digest) < 32:
            _permute(state)
    return bytes(digest[:32])


def load_abi(path: Path | str) -> tuple[AbiEntry, ...]:
    """Read an ABI document and return its function and event entries."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise AbiError(f"cannot read {path}: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise AbiError(f"invalid JSON in {path}: line {exc.lineno}") from exc
    if isinstance(payload, dict):
        payload = payload.get("abi", [])
    if not isinstance(payload, list):
        raise AbiError("ABI document must be a list or an object with an 'abi' list")
    entries = []
    for item in payload:
        if not isinstance(item, dict):
            raise AbiError("every ABI entry must be an object")
        entry = AbiEntry.from_json(item)
        if entry is not None:
            entries.append(entry)
    return tuple(entries)


def selectors(entries: tuple[AbiEntry, ...]) -> tuple[SelectorRecord, ...]:
    """Return one record per function entry, ordered by selector."""
    records = []
    for entry in entries:
        if entry.kind != "function":
            continue
        digest = keccak256(entry.signature.encode("utf-8"))
        records.append(
            SelectorRecord(
                name=entry.name,
                signature=entry.signature,
                selector="0x" + digest[:4].hex(),
            )
        )
    return tuple(sorted(records, key=lambda record: record.selector))


def event_topics(entries: tuple[AbiEntry, ...]) -> tuple[EventTopic, ...]:
    """Return one record per non-anonymous event entry, ordered by signature."""
    records = []
    for entry in entries:
        if entry.kind != "event" or entry.anonymous:
            continue
        digest = keccak256(entry.signature.encode("utf-8"))
        records.append(
            EventTopic(
                name=entry.name,
                signature=entry.signature,
                topic0="0x" + digest.hex(),
                indexed=entry.indexed_count,
            )
        )
    return tuple(sorted(records, key=lambda record: record.signature))
