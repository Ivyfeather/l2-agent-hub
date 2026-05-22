---
name: trace-design
user-invocable: true
description: "Generate and review minimal positive TL-Test-New Trace Mode inputs for Matrix Scenario validation. Use when designing matrix trace files, proposing trace coverage for an HBL2 Design, or checking trace opcode/agentId/fence legality."
applyTo:
  - "traces/**"
  - "configs/**/*.tltest.ini"
  - ".github/skills/tl-test-new-skill/references/trace-mode.md"
---

# Trace Design Skill

## Output Contract

A trace proposal must include:

- A valid trace body, one operation per line:
  ```text
  OP ADDR_HEX AGENT_ID
  ```
- A short table explaining each operation's intent.
- The agent type used by each operation.
- Any required fences and why they are present.
- A statement that the trace is a proposal until human-confirmed as the acceptance trace.

## Supported Operations

| Opcode | Agent type | Meaning |
|--------|------------|---------|
| `LD` | `CAgent` | CAgent Read |
| `ST` | `CAgent` | CAgent Write |
| `EV` | `CAgent` | CAgent Evict |
| `IF` | `ULAgent` | ULAgent Read |
| `CR` | `MAgent` | MAgent Read with modify |
| `MR` | `MAgent` | MAgent Read |
| `MW` | `MAgent` | MAgent Write |
| `FE` | Any agent | Fence |

`FE` defaults to `agentId = 0` unless a request explicitly needs another issuing agent.

## Agent ID Mapping

Trace `agentId` is a logical ID partitioned by agent type, not the DUT device ID.

- `core.tl_c = C`
- `core.tl_ul = U`
- `core.tl_m = M`

- `CAgent`: `0 ... C - 1`
- `ULAgent`: `C ... C + U - 1`
- `MAgent`: `C + U ... C + U + M - 1`

Never emit an opcode on the wrong agent type. If agent counts are unknown, read the target `.tltest.ini` or ask.

## Fence Rules

- If different agent types access the same address, insert `FE` between those accesses.
- Do not produce consecutive same-address accesses from different agent types without an intervening `FE`.
- Different agent types may access different addresses without a fence.
- Use fences to separate write-then-read phases when the later operation observes the earlier operation's result.

## Evict Rules

- Do not emit `EV` as the first operation on an address.
- Before `EV`, the same `CAgent` must first perform `LD` or `ST` to bring that address into L1.
- Treat `EV` without a prior same-address `LD`/`ST` warm-up as invalid, because it is a no-op and does not exercise eviction behavior.

## Matrix Address Rules

- Treat every `MAgent` address as belonging to exactly one of two classes:
  - Read-only matrix address: may use `MR` only.
  - Read/write matrix address: may use `CR` and `MW`.
- Do not mix those classes on the same address.
- If an address is ever used by `MW`, then any matrix read of that same address must be `CR`, not `MR`.
- `MR` and `MW` must never target the same address in one trace.
- In short, reject any same-address `MR -> MW`, `MW -> MR`, or `MR -> CR/MW` pattern that reclassifies the address.
- When generating a trace, decide the class of each matrix address up front and keep that classification stable for the entire trace.

## Minimal Positive Trace Workflow

1. Identify the Matrix Access semantics from the Design Request.
2. Read agent counts from the target config when available.
3. Classify each matrix address as read-only or read/write before choosing opcodes.
4. Choose the shortest positive sequence that exercises the intended behavior.
5. Include Write-Then-Read Coverage by default, but use `CR` rather than `MR` for any read/write matrix address.
6. Optionally suggest one Ordinary Access Sanity Check.
7. Warm up every address targeted by `EV` with a prior same-address `LD` or `ST` on the same `CAgent`.
8. Validate every opcode against the agent type table.
9. Validate same-address cross-agent transitions have an intervening `FE`.
10. Validate that no matrix address violates the read-only vs read/write classification.
11. Present the trace as a Trace Proposal for human confirmation.

For deterministic checks, run:

```bash
python .github/skills/trace-design/scripts/validate_trace.py TRACE --config CONFIG
```

## Example

Assume `core.tl_c = 1`, `core.tl_ul = 1`, and `core.tl_m = 1`, so `CAgent = 0`, `ULAgent = 1`, and `MAgent = 2`.

```text
MW 0x00001000 2
FE 0x00000000 0
CR 0x00001000 2
FE 0x00000000 0
LD 0x00002000 0
```

Here `MW`/`CR` use a read/write `MAgent` address, `FE` separates phases, and `LD` is an optional ordinary sanity check.

## Rejection Checklist

- The line format is not `OP ADDR_HEX AGENT_ID`.
- Any opcode is assigned to the wrong agent type.
- Any logical `agentId` is outside the configured range for that agent type.
- Different agent types access the same address without an intervening `FE`.
- Any `EV` occurs before the same `CAgent` has performed `LD` or `ST` on that address.
- Any matrix address is used by both `MR` and `MW`, or switches between read-only and read/write semantics.
- The proposal lacks Write-Then-Read Coverage and the Design Request did not explicitly narrow the behavior.
- The proposal is presented as final acceptance input without human confirmation.
