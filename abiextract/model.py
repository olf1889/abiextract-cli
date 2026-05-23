"""Dataclass views over the raw ABI JSON structure."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AbiParam:
    """One input or output parameter of an ABI entry."""

    name: str
    type: str
    indexed: bool = False
    components: tuple["AbiParam", ...] = ()

    @classmethod
    def from_json(cls, raw: dict) -> "AbiParam":
        components = tuple(cls.from_json(item) for item in raw.get("components", ()))
        return cls(
            name=raw.get("name", ""),
            type=raw.get("type", ""),
            indexed=bool(raw.get("indexed", False)),
            components=components,
        )

    def canonical(self) -> str:
        """Canonical type spelling used inside a hashed signature."""
        if self.type.startswith("tuple"):
            inner = ",".join(part.canonical() for part in self.components)
            return f"({inner}){self.type[len('tuple'):]}"
        return self.type


@dataclass(frozen=True)
class AbiEntry:
    """A single function or event declaration."""

    kind: str
    name: str
    inputs: tuple[AbiParam, ...] = ()
    anonymous: bool = False

    @classmethod
    def from_json(cls, raw: dict) -> "AbiEntry | None":
        kind = raw.get("type", "function")
        if kind not in ("function", "event"):
            return None
        inputs = tuple(AbiParam.from_json(item) for item in raw.get("inputs", ()))
        return cls(
            kind=kind,
            name=raw.get("name", ""),
            inputs=inputs,
            anonymous=bool(raw.get("anonymous", False)),
        )

    @property
    def signature(self) -> str:
        return f"{self.name}({','.join(param.canonical() for param in self.inputs)})"

    @property
    def indexed_count(self) -> int:
        return sum(1 for param in self.inputs if param.indexed)


@dataclass(frozen=True)
class SelectorRecord:
    """A function signature together with its 4-byte selector."""

    name: str
    signature: str
    selector: str

    def as_dict(self) -> dict:
        return {"name": self.name, "signature": self.signature, "selector": self.selector}


@dataclass(frozen=True)
class EventTopic:
    """An event signature together with its 32-byte topic0 hash."""

    name: str
    signature: str
    topic0: str
    indexed: int
    anonymous: bool = False

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "signature": self.signature,
            "topic0": self.topic0,
            "indexed": self.indexed,
            "anonymous": self.anonymous,
        }
