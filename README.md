# abiextract-cli

Reads an ABI JSON document and prints the 4-byte selector of every function plus
the 32-byte topic0 hash of every non-anonymous event. Hashing is Keccak-256,
written in pure Python so the tool runs on a bare interpreter with no installs.

## Quick start

```
python -m abiextract token.abi.json --selectors
```

Plain ABI arrays and artifact files that nest the array under an `abi` key are
both accepted.

```
0x70a08231  balanceOf(address)
0xa9059cbb  transfer(address,uint256)
```

## Options

| Flag | Default | Description |
| --- | --- | --- |
| `abi` | required | Path to the ABI JSON document |
| `--selectors` | off | Print function selectors only |
| `--topics` | off | Print event topic0 hashes only |
| `--json` | off | Emit a JSON document instead of aligned text |
| `--out PATH` | stdout | Write the result to PATH |

Passing neither `--selectors` nor `--topics` prints both record sets. Event lines
carry an `indexed=N` suffix that counts the indexed parameters of the event.

## JSON output

```
python -m abiextract token.abi.json --topics --json
```

```json
{
  "topics": [
    {
      "name": "Transfer",
      "signature": "Transfer(address,address,uint256)",
      "topic0": "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
      "indexed": 2,
      "anonymous": false
    }
  ]
}
```

Tuple parameters are expanded to their canonical form before hashing, so
`tuple[]` inputs hash as `(address,uint24)[]` rather than as a struct name.

## Exit codes

- `0` the ABI was read and the requested records were written
- `2` the file is missing, unreadable, or not a valid ABI document

## Tests

```
python -m unittest discover -s tests -v
```
