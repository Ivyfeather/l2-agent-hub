---
name: autodebug
description: Triages simulation run directories for cache and interconnect failures, detects data mismatch, timeout, or assertion from logs, and performs first-pass analysis with bundled addr/stall tooling. Use when an agent is inspecting a run/result directory, sees data mismatch, timeout, hang, assertion, or needs address-oriented cache/TL transaction analysis.
---

# AutoDebug

Uses the current run result directory as input. It scans logs, classifies the failure, checks local artifacts, and directly runs bundled analysis when safe.

## Quick start

1. Treat the current task as "triage one concrete run/result directory".
2. Run:

```bash
python scripts/triage_run.py --run-dir /path/to/run
```

3. Read the JSON result first.
4. Use the short human summary and `next_steps` to continue debugging.

## Workflow

### 1. Scan the run directory

- Search only inside the provided run directory.
- Inspect log files directly; do not assume fixed filenames.
- Classify the failure as one of:
  - `data_mismatch`
  - `timeout`
  - `assertion`
  - `unknown`

### 2. Choose analysis mode

- If the logs show `data mismatch` and a concrete address can be extracted, run bundled `addr` analysis.
- If the logs show `timeout` or `hang` and there is no concrete address, run bundled `stall` analysis.
- If the logs show `assertion`, do not run the bundled analyzer yet.
- If assertion analysis later yields a concrete address, it is valid to run:

```bash
python scripts/autodebug_analyze.py addr -p /path/to/run -a 0xADDR
```

### 3. Check preconditions before executing

- `addr` requires exactly one `.db` and one `.fst` inside the run directory tree.
- `stall` requires exactly one `.db` inside the run directory tree.
- If required artifacts are missing or ambiguous, stop and report that clearly.

### 4. Produce output

Return structured triage data first, then a short human-readable summary.

The structured result should include:

- `failure_type`
- `address`
- `autodebug_mode`
- `preconditions`
- `artifacts`
- `analysis`
- `next_steps`

## Output guidance

- Keep the summary short.
- Prefer concrete observation points over vague advice.
- For `addr`, point follow-up analysis to `bank/set/tag` and relevant main-pipe wave signals.
- For `stall`, point follow-up analysis to unmatched `site/source/address/channel/opcode` transactions and their expected response path.
- For `assertion`, explain that no bundled analysis was run yet and suggest extracting a failing address or narrowing the assertion context first.

## Files

- Main triage entry: [scripts/triage_run.py](scripts/triage_run.py)
- Direct analyzer: [scripts/autodebug_analyze.py](scripts/autodebug_analyze.py)
- Bundled formatter support is embedded in the skill scripts; no external `convert_tllog.sh` or `convert_mp.sh` path is required.
- FST hierarchy analysis uses the installed `pylibfst` Python package.
- Detailed behavior and output contract: [REFERENCE.md](REFERENCE.md)
