import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from abiextract.cli import main
from abiextract.extract import AbiError, event_topics, keccak256, load_abi, selectors
from abiextract.model import AbiEntry

TOKEN_ABI = [
    {
        "type": "function",
        "name": "balanceOf",
        "inputs": [{"name": "owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "transfer",
        "inputs": [
            {"name": "to", "type": "address"},
            {"name": "value", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "event",
        "name": "Transfer",
        "inputs": [
            {"name": "from", "type": "address", "indexed": True},
            {"name": "to", "type": "address", "indexed": True},
            {"name": "value", "type": "uint256", "indexed": False},
        ],
    },
    {"type": "constructor", "inputs": []},
]


def write_abi(directory: Path) -> Path:
    path = directory / "token.abi.json"
    path.write_text(json.dumps({"abi": TOKEN_ABI}), encoding="utf-8")
    return path


class KeccakTest(unittest.TestCase):
    def test_empty_digest(self):
        digest = keccak256(b"")
        self.assertEqual(
            digest.hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )


class ExtractionTest(unittest.TestCase):
    def test_known_selectors(self):
        with TemporaryDirectory() as tmp:
            entries = load_abi(write_abi(Path(tmp)))
        found = {record.signature: record.selector for record in selectors(entries)}
        self.assertEqual(found["transfer(address,uint256)"], "0xa9059cbb")
        self.assertEqual(found["balanceOf(address)"], "0x70a08231")

    def test_transfer_topic(self):
        with TemporaryDirectory() as tmp:
            entries = load_abi(write_abi(Path(tmp)))
        records = event_topics(entries)
        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0].topic0,
            "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
        )
        self.assertEqual(records[0].indexed, 2)

    def test_tuple_canonicalisation(self):
        entry = AbiEntry.from_json(
            {
                "type": "function",
                "name": "swap",
                "inputs": [
                    {
                        "name": "path",
                        "type": "tuple[]",
                        "components": [
                            {"name": "token", "type": "address"},
                            {"name": "fee", "type": "uint24"},
                        ],
                    }
                ],
            }
        )
        self.assertIsNotNone(entry)
        self.assertEqual(entry.signature, "swap((address,uint24)[])")

    def test_anonymous_event_skipped(self):
        entry = AbiEntry.from_json(
            {
                "type": "event",
                "name": "Ping",
                "anonymous": True,
                "inputs": [{"name": "who", "type": "address", "indexed": True}],
            }
        )
        self.assertIsNotNone(entry)
        self.assertEqual(event_topics((entry,)), ())

    def test_rejects_non_list_abi(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps({"abi": 5}), encoding="utf-8")
            with self.assertRaises(AbiError):
                load_abi(path)


class CliTest(unittest.TestCase):
    def test_json_output(self):
        with TemporaryDirectory() as tmp:
            path = write_abi(Path(tmp))
            out = Path(tmp) / "out.json"
            code = main([str(path), "--selectors", "--json", "--out", str(out)])
            self.assertEqual(code, 0)
            document = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(list(document), ["selectors"])
        self.assertEqual(len(document["selectors"]), 2)

    def test_missing_file_returns_two(self):
        self.assertEqual(main(["/nonexistent/token.abi.json", "--topics"]), 2)
