# Codex Instructions for HBL2 Matrix Trace Work

This repository uses the `l2-agent-hub` workflow for HBL2 Matrix Trace
agentic coding. Read this file first, then read `CONTEXT.md` before making
design, ownership, or verification decisions.

## Instruction Layers

- `AGENTS.md`: durable Codex rules for this target repository.
- `CONTEXT.md`: shared domain language, acceptance rules, and ownership rules.
- `.github/prompts/run-design-loop.prompt.md`: entry prompt for one Matrix Trace
  design loop.
- `.github/agents/*.agent.md`: role prompts for multi-agent execution.
- `skills/*/SKILL.md`: Codex-discoverable reusable workflows and references.
- `.github/skills/*/SKILL.md`: canonical installed copy of the same skills for
  agent systems that read assets from `.github`.

If the current Codex runtime does not automatically instantiate subagents, treat
the relevant `.github/agents/*.agent.md` file as the role contract and execute
that role in the current session.

## Default Matrix Workflow

For a Matrix Design Request, use `.github/prompts/run-design-loop.prompt.md` as
the task entry point and `matrix-design-coordinator` as the controlling role.

The coordinator owns sequencing, owner selection, review delegation, build/run
decisions, failure classification, retry limits, and human review stops.

Default acceptance is the Minimum Matrix Regression:

- HBL2 TL Version passes the Matrix Scenario in Trace Mode.
- HBL2 CHI Version passes the same Matrix Scenario in Trace Mode.
- A pass means TL-Test-New completes normally for the Acceptance Trace.

Implementation is staged:

1. Prove the HBL2 Design on the HBL2 TL Version first.
2. After TL passes, carry the same Matrix Access semantics into the HBL2 CHI
   Version.
3. Finish by running both variants for final acceptance.

## Role Prompt Usage

- `matrix-design-coordinator`: default entry role for a Design Request.
- `hbl2-matrix-implementer`: use only for HBL2 hardware behavior changes.
- `hbl2-matrix-reviewer`: use to review HBL2 changes before build.
- `tltest-matrix-support`: use only for trace, config, PortGen, script,
  framework glue, or OpenLLC TestTop adaptation changes.
- `tltest-support-reviewer`: use to review TL-Test-New support changes before
  build.
- `matrix-failure-analyst`: use for compile, run, log, config, trace, and
  waveform-backed failure classification.

Keep role prompts thin: role identity, ownership boundary, stop conditions, and
output format belong in agent files. Reusable knowledge and commands belong in
skills.

## Skill Routing

- Load `hbl2-framework` when reading or changing HBL2 hardware code.
- Load `tl-test-new-skill` when building, running, configuring, or debugging
  TL-Test-New.
- Load `trace-design` when generating, validating, or reviewing Trace Mode
  inputs.
- Load `autodebug` for concrete run directories with data mismatch, timeout,
  hang, assertion, or address-oriented cache/TL symptoms.
- Load `fst-mcp` when waveform evidence from FST files is required.

Prefer `skills/<name>/SKILL.md` when present. If a skill is not available through
Codex skill discovery, read `.github/skills/<name>/SKILL.md` directly.

## Ownership Rules

- Use one repair owner per round.
- Default owner for timeout, response leak, data mismatch, or missing response
  is HBL2 Design unless evidence shows TL-Test-New did not issue the expected
  request.
- Modify TL-Test-New support only with Framework Evidence or explicit user
  permission.
- Do not weaken validation, disable scoreboards, bypass data correctness,
  relax timeout checks, or change an Acceptance Trace to make a failing design
  pass.
- OpenLLC TestTop may be adapted for validation. OpenLLC implementation changes
  require human decision when protocol evidence is conclusive.
- Stop for human review after two failed repair attempts for the same root cause
  without new evidence.

## Trace Rules

- A Trace Proposal becomes an Acceptance Trace only after human confirmation.
- Do not write trace files or update configs for an unconfirmed proposal.
- Validate trace legality with:

```bash
python .github/skills/trace-design/scripts/validate_trace.py <trace> --config <config>
```

## Build And Run

Canonical Matrix Trace build targets:

```bash
make coupledL2-test-matrix-trace
make openLLC-test-matrix-trace
```

Canonical Matrix Trace run targets:

```bash
make run_coupledL2-test-matrix-trace
make run_openLLC-test-matrix-trace
```

Use unique `SUFFIX` values when running independent targets in parallel so
`main/build`, `verilated`, and `run` directories do not collide.

After an HBL2-owned repair passes the TL-side Matrix Scenario and before CHI
Follow-Up, stage only the intended HBL2 files from that repair round:

```bash
git -C dut/HBL2 add <paths>
```

Do not mass-stage unrelated HBL2 changes.
