#!/usr/bin/env python3
"""Validate TL-Test-New trace opcode, agentId, fence, and EV warm-up legality."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

OP_AGENT = {
    "LD": "C",
    "ST": "C",
    "EV": "C",
    "IF": "UL",
    "CR": "M",
    "MR": "M",
    "MW": "M",
}


def read_counts(config: Path | None, args: argparse.Namespace) -> dict[str, int]:
    counts = {"C": args.tl_c, "UL": args.tl_ul, "M": args.tl_m}
    if config is not None:
        text = config.read_text(encoding="utf-8")
        for key, agent in [("c", "C"), ("ul", "UL"), ("m", "M")]:
            match = re.search(rf"^\s*core\.tl_{key}\s*=\s*(\d+)\s*$", text, re.MULTILINE)
            if match:
                counts[agent] = int(match.group(1))
    if any(value is None for value in counts.values()):
        missing = ", ".join(k for k, v in counts.items() if v is None)
        raise SystemExit(f"missing agent counts: {missing}; pass --config or explicit counts")
    return {k: int(v) for k, v in counts.items()}


def agent_for_id(agent_id: int, counts: dict[str, int]) -> str | None:
    c_end = counts["C"]
    ul_end = c_end + counts["UL"]
    m_end = ul_end + counts["M"]
    if 0 <= agent_id < c_end:
        return "C"
    if c_end <= agent_id < ul_end:
        return "UL"
    if ul_end <= agent_id < m_end:
        return "M"
    return None


def validate(trace: Path, counts: dict[str, int]) -> list[str]:
    errors: list[str] = []
    fence_epoch = 0
    last_access: dict[int, tuple[str, int, int]] = {}
    cagent_warm_lines: dict[tuple[int, int], int] = {}

    for line_no, raw in enumerate(trace.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split()
        if len(parts) != 3:
            errors.append(f"L{line_no}: expected 'OP ADDR_HEX AGENT_ID'")
            continue

        op, addr_s, agent_s = parts
        try:
            addr = int(addr_s, 16)
            agent_id = int(agent_s, 0)
        except ValueError:
            errors.append(f"L{line_no}: address must be hex and agentId must be integer")
            continue

        actual_agent = agent_for_id(agent_id, counts)
        if actual_agent is None:
            total = counts["C"] + counts["UL"] + counts["M"]
            errors.append(f"L{line_no}: agentId {agent_id} outside configured range 0..{total - 1}")
            continue

        if op == "FE":
            fence_epoch += 1
            continue

        expected_agent = OP_AGENT.get(op)
        if expected_agent is None:
            errors.append(f"L{line_no}: unsupported opcode {op}")
            continue
        if actual_agent != expected_agent:
            errors.append(f"L{line_no}: {op} requires {expected_agent}Agent, got {actual_agent}Agent")
            continue

        if op == "EV":
            warm_key = (addr, agent_id)
            warm_line = cagent_warm_lines.get(warm_key)
            if warm_line is None:
                errors.append(
                    f"L{line_no}: EV on {addr_s} by CAgent {agent_id} requires prior same-address "
                    "LD/ST by the same CAgent"
                )
                continue

        previous = last_access.get(addr)
        if previous is not None:
            prev_agent, prev_line, prev_epoch = previous
            if prev_agent != actual_agent and prev_epoch == fence_epoch:
                errors.append(
                    f"L{line_no}: {op} accesses {addr_s} from {actual_agent}Agent after "
                    f"L{prev_line} {prev_agent}Agent without FE"
                )
        last_access[addr] = (actual_agent, line_no, fence_epoch)
        if op in {"LD", "ST"} and actual_agent == "C":
            cagent_warm_lines[(addr, agent_id)] = line_no

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--tl-c", type=int)
    parser.add_argument("--tl-ul", type=int)
    parser.add_argument("--tl-m", type=int)
    args = parser.parse_args()

    counts = read_counts(args.config, args)
    errors = validate(args.trace, counts)
    if errors:
        print("trace validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("trace validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
