# AutoDebug Reference

## Scope

This skill is a first-pass triage and analysis workflow for one concrete simulation run directory.

It is designed for cases where an agent is already reading logs from a run/result directory and needs to:

- identify whether the failure is a data mismatch, timeout/hang, assertion, or unknown
- decide whether bundled analysis should run
- extract a concise, structured debugging result
- suggest the next concrete waveform or transaction checks

## Decision tree

### `data_mismatch`

Run `addr` only if:

- a concrete address is found in the logs
- exactly one `.db` exists under the run directory
- exactly one `.fst` exists under the run directory

If any of those are missing, return the classification and explain which precondition failed.

### `timeout`

Run `stall` only if:

- exactly one `.db` exists under the run directory

This mode does not require `.fst`.

### `assertion`

Do not run bundled analysis automatically.

Return:

- `autodebug_mode: "none"`
- a concise explanation
- next steps focused on locating the assertion context

If a later step yields a concrete address, direct analysis may still use `addr`.

## Address extraction

The triage script tries a small set of stable forms:

- `0x...`
- `addr=0x...`
- `addr: 0x...`
- `address=0x...`
- `address: 0x...`
- `mismatch at 0x...`

If several addresses appear, it prefers the one nearest to the strongest mismatch line.

## Structured result schema

The triage script prints JSON with this shape:

```json
{
  "run_dir": "/abs/path/to/run",
  "failure_type": "data_mismatch",
  "log_candidates": [
    {
      "path": "/abs/path/to/run/sim.log",
      "score": 42,
      "matched_patterns": ["data_mismatch", "address"]
    }
  ],
  "address": "0x8104df80",
  "autodebug_mode": "addr",
  "preconditions": {
    "db": {"ok": true, "path": "/abs/path/to/run/foo.db"},
    "fst": {"ok": true, "path": "/abs/path/to/run/foo.fst"},
    "address": {"ok": true, "value": "0x8104df80"}
  },
  "artifacts": {
    "db_files": ["/abs/path/to/run/foo.db"],
    "fst_files": ["/abs/path/to/run/foo.fst"]
  },
  "analysis": {
    "summary": "Short summary",
    "details": {}
  },
  "next_steps": [
    "Concrete next step 1",
    "Concrete next step 2"
  ],
  "human_summary": "Short human-readable summary."
}
```

## Direct analyzer behavior

### `addr`

The bundled analyzer:

- reads matching `TLLog` rows for the target address
- scans the `.fst` hierarchy to infer `tagBits`, `setBits`, and `bankBits`
- decodes the address into `tag/set/bank`
- queries `L2MP` rows for the decoded `(bank, set)`

### `stall`

The bundled analyzer:

- reads all `TLLog` rows from sqlite
- detects unmatched request/response pairs
- reports unmatched entries in a structured form

## Portability

This skill is self-contained:

- no absolute path references
- no dependency on external conversion shell scripts; their formatting behavior is rewritten into the bundled analyzer
- FST reader support is bundled under `vendor/fst`

If local FST support is unavailable, `addr` degrades gracefully and reports the missing capability instead of failing silently.
