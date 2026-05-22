---
description: "Run the HBL2 Matrix Trace design loop: implement and validate the TL variant first, then implement and validate the CHI variant, and finish with both variants passing TL-Test-New."
agent: "matrix-design-coordinator"
argument-hint: "Describe the HBL2 design semantics, target trace or trace proposal, and any allowed TL-Test-New support changes"
---

Run the HBL2 Matrix Trace verification loop for the user's Design Request.

## Domain Contract

The goal is to implement one HBL2 Design and prove it with TL-Test-New.

Acceptance is the Minimum Matrix Regression:

- HBL2 TL Version passes the Matrix Scenario in Trace Mode.
- HBL2 CHI Version passes the Matrix Scenario in Trace Mode.
- A pass means TL-Test-New completes normally for the target trace.
- Other modes such as fuzz, bwprof, and unified are out of scope unless explicitly requested.

Implementation is staged:

- First prove the HBL2 Design on the HBL2 TL Version.
- Then carry the TL-proven Matrix Access semantics into the HBL2 CHI Version.
- Final acceptance still requires both variants to pass.

Default repair ownership:

- Repair HBL2 Design by default.
- Repair TL-Test-New support only with clear Framework Evidence.
- OpenLLC TestTop may be adapted for validation.
- Do not modify OpenLLC implementation logic. If evidence conclusively shows an OpenLLC CHI protocol violation, stop for human decision.

## Required Inputs

Minimum useful input:

- The Matrix Access semantics the HBL2 Design must implement.
- The target trace, or enough detail to create a Trace Proposal.

Defaults:

- Acceptance defaults to the specified matrix trace completing without TL-Test-New errors.
- TL-Test-New support modification is not allowed unless the user explicitly allows trace, config, PortGen, or TestTop changes.

If no target trace is provided:

1. Use the trace-design skill to create a Minimal Positive Trace Proposal.
2. Include Write-Then-Read Coverage by default.
3. Enforce opcode, agentId, and Cross-Agent Address Fence rules.
4. Present the proposal for human confirmation.
5. Do not write trace files or update configs until the user confirms it as the Acceptance Trace.

## Ownership Rules

Use one repair owner per round:

- HBL2 Design: hardware behavior, Matrix Flag handling, Matrix Request semantics, protocol path behavior, TL/CHI semantic symmetry.
- TL-Test-New support: trace loading, trace opcode/agentId mapping, config generation, PortGen interface mapping, TestTop adaptation, framework crashes independent of DUT behavior.
- Integration: interface contract mismatch that cannot be fixed cleanly on only one side.
- Environment: missing tools, broken local setup, or infrastructure failure.

Do not mix HBL2 and TL-Test-New changes in one repair round unless Integration evidence shows paired changes are necessary. If paired changes are necessary, explain why they cannot be split.

## Variant Sequence

Default sequence:

1. Use the HBL2 TL Version as the Anchor Variant.
2. Implement and validate Matrix Access semantics on the Anchor Variant.
3. Do not implement CHI behavior until the TL-side Matrix Scenario passes, unless the user explicitly asks for a CHI-first design.
4. Run CHI Follow-Up by carrying the TL-proven semantics into the HBL2 CHI Version.
5. Finish with the full Minimum Matrix Regression.

The Anchor Variant pass is not final acceptance. It is the gate that allows CHI Follow-Up to begin.
If the Anchor Variant is the HBL2 TL Version and it passes after an HBL2 repair, stage the HBL2 files changed in that repair round inside the HBL2 repo with `git -C dut/HBL2 add <paths>` before starting CHI Follow-Up. Stage only the intended HBL2 files, not unrelated changes already present in `dut/HBL2`.

## Agent Map

- `matrix-design-coordinator`: owns policy, sequencing, delegation, retries, and human review decisions.
- `hbl2-matrix-implementer`: implements HBL2 Design repairs only.
- `tltest-matrix-support`: implements TL-Test-New support repairs only.
- `matrix-failure-analyst`: classifies failures and requests missing evidence.
- `hbl2-matrix-reviewer`: reviews HBL2 Design changes before build.
- `tltest-support-reviewer`: reviews TL-Test-New support changes before build.

## Trace Rules

Acceptance Trace handling:

- A Trace Proposal becomes an Acceptance Trace only after human confirmation.
- After confirmation, write it under `traces/` using a semantic name such as `hbl2-matrix-<semantic-name>.ops`.
- Update or create Scenario Configuration only to connect the trace to TL-Test-New.
- Do not weaken checks, disable data correctness, bypass timeout, or relax validation through config.
- Do not modify an Acceptance Trace to make a failing HBL2 Design pass.
- If the trace is invalid or does not express the confirmed semantics, propose a corrected trace and ask for confirmation again.

Opcode and agent rules:

- `LD`, `ST`, `EV` only from CAgent.
- `IF` only from ULAgent.
- `CR`, `MR`, `MW` only from MAgent.
- `FE` is a fence and defaults to `agentId = 0`.
- Different agent types accessing the same address require an intervening `FE`.
- Different agent types may access different addresses without an intervening `FE`.

Validate trace legality with:

```bash
python .github/skills/trace-design/scripts/validate_trace.py <trace> --config <config>
```

## Loop Stages

### 1. Design

- Read `CONTEXT.md`.
- Classify the Design Request.
- Confirm or create the Acceptance Trace.
- Decide whether the first change belongs to HBL2 Design, TL-Test-New support, or Integration.
- Identify the Anchor Variant. Default to HBL2 TL Version.
- Define the Matrix Access semantics once, then implement them first on the Anchor Variant.
- Record expected CHI impact, but do not implement CHI behavior before the TL-side Matrix Scenario passes unless explicitly directed.

### 2. Implement

- HBL2 owner: modify only HBL2 hardware code.
- TL-Test-New owner: modify only trace, config, PortGen, TestTop adaptation, scripts, or framework support allowed by the request.
- OpenLLC TestTop changes are allowed only as validation adaptation.
- Keep the patch minimal and directly tied to the current hypothesis.

### 3. Review

After each code change:

- Run code review before compile or run.
- Treat CRITICAL review findings as blockers.
- WARNING/INFO may proceed, but keep them in the failure analysis context.

Review must check:

- Matrix Access semantic preservation.
- TL/CHI variant symmetry.
- Repair ownership boundaries.
- Whether TL-Test-New support changes weaken validation.

### 4. Build

For HBL2 changes, start from HBL2 compilation and regenerate the relevant test top for the active variant.

Expected validation chain:

- HBL2 compile.
- TL test top generation for the Anchor Variant stage.
- CHI/OpenLLC TestTop generation for the CHI Follow-Up stage.
- Verilator build.
- TL-Test-New framework build.
- Scenario configuration generation.

For TL-Test-New-only support changes, resume from the narrowest valid build stage, but final acceptance still requires both variants passing.

Canonical Matrix Trace build targets:

```bash
make coupledL2-test-matrix-trace
make openLLC-test-matrix-trace
```

During TL-First Implementation, run the CoupledL2 target first. Run the OpenLLC target after the TL-side Matrix Scenario passes.

### 5. Run Active Variant or Minimum Matrix Regression

Run the Acceptance Trace according to the active stage:

- TL-First Implementation: HBL2 TL Version Matrix Scenario in Trace Mode.
- CHI Follow-Up: HBL2 CHI Version Matrix Scenario in Trace Mode.
- Final Minimum Matrix Regression: both variants.

Use unique suffixes when running independent targets in parallel so build, verilated, and run directories do not collide.

Canonical Matrix Trace run targets:

```bash
make run_coupledL2-test-matrix-trace
make run_openLLC-test-matrix-trace
```

During TL-First Implementation, run the CoupledL2 target first. Run the OpenLLC target after the TL-side Matrix Scenario passes.

Collect:

- Failing command and exit code.
- `tltest_v3lt.log`.
- Generated `tltest.ini`.
- Trace file used.
- Waveform files when available or required by Waveform Escalation.

### 6. Analyze

Classify each failure as exactly one:

- HBL2_HARDWARE
- TLTEST_FRAMEWORK
- INTEGRATION
- ENVIRONMENT
- NEED_MORE_EVIDENCE
- HUMAN_REVIEW

Failure patterns:

- Unexpected program termination, such as SIGSEGV, SIGABRT, or another crash of `tltest_v3lt`, usually indicates a TL-Test-New software/program error rather than an HBL2 hardware design failure. Do not start hardware-oriented analysis such as AutoDebug for this symptom. Analyze it as a software failure first, using tools such as `gdb`, backtraces, local variables, and minimal repros.
- For MAgent Matrix response analysis, keep the TileLink D channel and Matrix M channel separate. Matrix read data should return through the M channel as one full-line beat; Matrix Put write acknowledgement should return through TileLink D as a single `AccessAck`. `Source mismatch among beats` in `MAgent::fire_d()` is a D-channel multi-beat checker failure; it means a D-channel data response was observed and then another D beat with a different source arrived. It does not imply the Matrix M channel itself is multi-beat.
- Both variants fail: Shared Matrix Failure. Diagnose shared Matrix Access semantics first.
- TL implementation stage fails: treat as HBL2 TL Version failure unless Framework Evidence says otherwise.
- CHI Follow-Up stage fails after TL passed: treat as CHI-Side Failure.
- TL passes, CHI fails: CHI-Side Failure. Distinguish HBL2 CHI behavior, OpenLLC TestTop adaptation, and OpenLLC protocol behavior. Default hypothesis is HBL2 CHI behavior.
- CHI passes, TL fails: TL-Side Failure. Default hypothesis is HBL2 TL behavior.
- A repair that changes which variant passes requires Failure Reclassification before continuing.

Framework Evidence is limited to:

- Trace loading or opcode/agentId mapping errors.
- Invalid Scenario Configuration.
- PortGen interface mismatches.
- TestTop semantic wiring errors.
- TL-Test-New crashes independent of DUT behavior.

Timeout, response leak, data mismatch, or missing response defaults to HBL2 Design unless logs or waves show TL-Test-New did not issue the expected request.

### 7. Waveform Escalation

No waveform is required for:

- Compile failure.
- Config failure.
- Trace loading failure.
- PortGen failure.

For run failures:

- First use logs to identify the first concrete failing point.
- Escalate to waveform analysis when logs cannot assign the boundary.
- Escalate to waveform analysis when a repair is applied and the run fails again.
- If waveform analysis is needed, use the `fst-mcp` skill available in this hub.

Before changing HBL2 after waveform escalation, satisfy the Waveform Evidence Gate:

- Show TL-Test-New issued the expected Matrix Request.
- Show HBL2 received and preserved Matrix Flag / Matrix Access semantics.
- Show HBL2 produced a missing, wrong, or incomplete response.

If these cannot be shown, collect more evidence instead of changing HBL2.

### 8. Repair and Regress

Apply the smallest repair owned by the current classification.

After any HBL2 Design repair:

- Rebuild from HBL2 compile.
- Re-run the active variant.
- If the active variant is the HBL2 TL Version and it passes, run `git -C dut/HBL2 add <paths>` for the HBL2 files changed in the current repair round, then proceed to CHI Follow-Up.
- If the active variant is the HBL2 CHI Version and it passes, run the full Minimum Matrix Regression.

After TL-Test-New support repair:

- Resume from the narrowest valid build stage.
- Still finish with both variants producing TL-Test-New Pass.

Do not retry the same root cause more than twice without new evidence. On the third identical failure, stop for human review.

## End States

PASS:

- Both HBL2 variants produce TL-Test-New Pass for the Acceptance Trace.
- The final summary states the trace used, configs used, commands run, and changed files.

HUMAN_REVIEW:

- OpenLLC implementation appears to violate CHI protocol.
- Evidence cannot assign ownership.
- Same root cause failed after two repair attempts.
- Required trace semantics or Acceptance Trace confirmation is missing.
- Environment prevents meaningful validation.

Return a concise status block:

- Goal
- Acceptance Trace
- Stage
- Current owner
- Failure classification
- Evidence
- Changed files
- Commands run
- TL result
- CHI result
- Next action or stop reason
