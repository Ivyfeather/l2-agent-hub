#!/usr/bin/env python3

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path


TEXT_EXTENSIONS = {
    ".log",
    ".txt",
    ".out",
    ".err",
    ".stdout",
    ".stderr",
}

LOG_NAME_HINTS = (
    "run",
    "sim",
    "emu",
    "verilator",
    "vcs",
    "xrun",
    "stdout",
    "stderr",
    "log",
)

FAILURE_PATTERNS = {
    "data_mismatch": [
        re.compile(r"data\s+mismatch", re.IGNORECASE),
        re.compile(r"mismatch", re.IGNORECASE),
    ],
    "timeout": [
        re.compile(r"\btimeout\b", re.IGNORECASE),
        re.compile(r"\btime out\b", re.IGNORECASE),
        re.compile(r"\bhang\b", re.IGNORECASE),
        re.compile(r"no progress", re.IGNORECASE),
        re.compile(r"stuck", re.IGNORECASE),
    ],
    "assertion": [
        re.compile(r"\bassert(?:ion)?\b", re.IGNORECASE),
        re.compile(r"\bassert failed\b", re.IGNORECASE),
        re.compile(r"\bpanic\b", re.IGNORECASE),
        re.compile(r"\bfatal\b", re.IGNORECASE),
    ],
}

ADDRESS_PATTERNS = [
    re.compile(r"\b(?:addr|address)\s*[:=]\s*(0x[0-9a-fA-F]+)"),
    re.compile(r"\bmismatch(?:\s+\w+){0,4}\s+at\s+(0x[0-9a-fA-F]+)", re.IGNORECASE),
    re.compile(r"\b(0x[0-9a-fA-F]+)\b"),
]


def parse_args():
    parser = argparse.ArgumentParser(description="Triage one simulation run directory.")
    parser.add_argument("--run-dir", required=True, help="Path to one concrete run/result directory")
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=4 * 1024 * 1024,
        help="Maximum bytes to read from each candidate log file",
    )
    return parser.parse_args()


def is_probably_text(path: Path) -> bool:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    lower_name = path.name.lower()
    return any(hint in lower_name for hint in LOG_NAME_HINTS)


def read_text_safely(path: Path, max_bytes: int) -> str:
    try:
        data = path.read_bytes()[:max_bytes]
    except OSError:
        return ""

    if b"\x00" in data:
        return ""
    return data.decode("utf-8", errors="replace")


def collect_log_candidates(run_dir: Path, max_bytes: int):
    candidates = []
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file():
            continue
        if not is_probably_text(path):
            continue
        text = read_text_safely(path, max_bytes)
        if not text.strip():
            continue
        scored = score_log_candidate(path, text)
        if scored["score"] <= 0:
            continue
        candidates.append(scored)

    candidates.sort(key=lambda item: (-item["score"], -item["size"], item["path"]))
    return candidates


def score_log_candidate(path: Path, text: str):
    matched_patterns = []
    score = 0
    lower_name = path.name.lower()

    for hint in LOG_NAME_HINTS:
        if hint in lower_name:
            score += 2

    for failure_type, patterns in FAILURE_PATTERNS.items():
        local_hits = 0
        for pattern in patterns:
            if pattern.search(text):
                local_hits += 1
        if local_hits:
            matched_patterns.append(failure_type)
            score += 20 * local_hits

    if any(pattern.search(text) for pattern in ADDRESS_PATTERNS):
        matched_patterns.append("address")
        score += 4

    score += min(len(text) // 4096, 5)
    return {
        "path": str(path.resolve()),
        "score": score,
        "size": len(text),
        "matched_patterns": matched_patterns,
        "text": text,
    }


def classify_failure(log_candidates):
    best_type = "unknown"
    best_score = -1
    best_candidate = None

    for candidate in log_candidates:
        text = candidate["text"]
        local_best_type = "unknown"
        local_best_score = -1
        for failure_type, patterns in FAILURE_PATTERNS.items():
            score = sum(5 for pattern in patterns if pattern.search(text))
            if score > local_best_score:
                local_best_type = failure_type
                local_best_score = score
        if local_best_score > best_score:
            best_type = local_best_type
            best_score = local_best_score
            best_candidate = candidate

    return best_type, best_candidate


def extract_address(text: str):
    best_match = None
    best_weight = -1

    mismatch_lines = []
    for match in re.finditer(r".{0,120}data\s+mismatch.{0,120}", text, re.IGNORECASE | re.DOTALL):
        mismatch_lines.append(match.start())

    for pattern_index, pattern in enumerate(ADDRESS_PATTERNS):
        for match in pattern.finditer(text):
            addr = match.group(1)
            pos = match.start()
            nearest_distance = min((abs(pos - x) for x in mismatch_lines), default=10**9)
            weight = 100 - min(nearest_distance, 100)
            weight += (len(ADDRESS_PATTERNS) - pattern_index) * 10
            if weight > best_weight:
                best_match = addr
                best_weight = weight

    return best_match


def find_unique_artifact(run_dir: Path, suffix: str):
    matches = sorted(path.resolve() for path in run_dir.rglob(f"*{suffix}") if path.is_file())
    ok = len(matches) == 1
    result = {
        "ok": ok,
        "matches": [str(path) for path in matches],
        "path": str(matches[0]) if ok else None,
        "count": len(matches),
    }
    return result


def build_preconditions(failure_type: str, address: str, db_info, fst_info):
    preconditions = {
        "db": {"ok": db_info["ok"], "path": db_info["path"], "count": db_info["count"]},
        "fst": {"ok": fst_info["ok"], "path": fst_info["path"], "count": fst_info["count"]},
        "address": {"ok": bool(address), "value": address},
    }

    if failure_type == "data_mismatch":
        preconditions["required"] = ["db", "fst", "address"]
    elif failure_type == "timeout":
        preconditions["required"] = ["db"]
    else:
        preconditions["required"] = []
    return preconditions


def choose_mode(failure_type: str, address: str):
    if failure_type == "data_mismatch" and address:
        return "addr"
    if failure_type == "timeout":
        return "stall"
    return "none"


def preconditions_satisfied(mode: str, preconditions):
    if mode == "addr":
        return preconditions["db"]["ok"] and preconditions["fst"]["ok"] and preconditions["address"]["ok"]
    if mode == "stall":
        return preconditions["db"]["ok"]
    return False


def run_analysis(run_dir: Path, mode: str, address: str):
    script_path = Path(__file__).resolve().parent / "autodebug_analyze.py"
    cmd = [sys.executable, str(script_path), mode, "-p", str(run_dir)]
    if mode == "addr":
        cmd.extend(["-a", address])

    completed = subprocess.run(cmd, capture_output=True, text=True)
    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    result = {
        "ran": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "summary": "",
        "details": {},
    }

    if stdout:
        try:
            payload = json.loads(stdout)
            result["summary"] = payload.get("summary", "")
            result["details"] = payload
        except json.JSONDecodeError:
            result["summary"] = "Analyzer ran but did not return JSON."
    return result


def build_next_steps(failure_type: str, mode: str, analysis, preconditions):
    if mode == "addr" and analysis.get("details"):
        details = analysis["details"]
        decoded = details.get("decoded_address", {})
        bank = decoded.get("bank")
        sset = decoded.get("set")
        tag = decoded.get("tag")
        return [
            f"Inspect waveform around the failing access and compare tag/set/bank against bank={bank}, set={sset}, tag={tag}.",
            "Check main-pipe signals around slices_0.mainPipe.task_s3_bits_tag and task_s3_bits_set for the failing line.",
            "Compare TLLog address transactions with L2MP rows at the decoded bank/set to see where the data diverges.",
        ]

    if mode == "stall" and analysis.get("details"):
        return [
            "Trace each unmatched request by site/source/address/channel/opcode to the expected response point in the waveform.",
            "Check whether the response path is blocked, dropped, or waiting on a dependency such as probe/ack ordering.",
            "Use the unmatched transactions as anchors when inspecting the stalled pipeline stage and arbitration path.",
        ]

    if failure_type == "assertion":
        return [
            "Locate the exact assertion site and surrounding context in the log before attempting automated transaction analysis.",
            "If later steps reveal a concrete address, rerun direct addr analysis on that address.",
        ]

    missing = [name for name in preconditions.get("required", []) if not preconditions[name]["ok"]]
    if missing:
        return [f"Resolve missing preconditions before rerunning analysis: {', '.join(missing)}."]

    return ["Manually inspect the highest-signal log candidate and determine whether a more specific failure signature is available."]


def build_human_summary(failure_type: str, mode: str, address: str, analysis):
    if mode == "addr" and analysis.get("summary"):
        return f"Detected data mismatch at {address}. Bundled addr analysis ran successfully and decoded the relevant cache location."
    if mode == "stall" and analysis.get("summary"):
        return "Detected timeout/hang. Bundled stall analysis ran successfully and reported unmatched requests."
    if failure_type == "assertion":
        return "Detected assertion failure. No bundled analysis was run because this path needs more context or a concrete address first."
    if failure_type == "data_mismatch" and not address:
        return "Detected data mismatch, but no concrete address could be extracted from the logs, so addr analysis was skipped."
    if mode != "none":
        return f"Detected {failure_type}, but bundled {mode} analysis could not run successfully."
    return "Run directory scanned, but no supported failure mode could be analyzed automatically."


def main():
    args = parse_args()
    run_dir = Path(args.run_dir).resolve()
    if not run_dir.is_dir():
        raise SystemExit(f"run directory not found: {run_dir}")

    log_candidates = collect_log_candidates(run_dir, args.max_bytes)
    failure_type, best_candidate = classify_failure(log_candidates)
    address = extract_address(best_candidate["text"]) if (best_candidate and failure_type == "data_mismatch") else None

    db_info = find_unique_artifact(run_dir, ".db")
    fst_info = find_unique_artifact(run_dir, ".fst")
    preconditions = build_preconditions(failure_type, address, db_info, fst_info)
    mode = choose_mode(failure_type, address)

    analysis = {
        "ran": False,
        "returncode": None,
        "stdout": "",
        "stderr": "",
        "summary": "",
        "details": {},
    }
    if mode != "none" and preconditions_satisfied(mode, preconditions):
        analysis = run_analysis(run_dir, mode, address)

    result = {
        "run_dir": str(run_dir),
        "failure_type": failure_type,
        "log_candidates": [
            {
                "path": candidate["path"],
                "score": candidate["score"],
                "matched_patterns": candidate["matched_patterns"],
            }
            for candidate in log_candidates[:5]
        ],
        "address": address,
        "autodebug_mode": mode,
        "preconditions": preconditions,
        "artifacts": {
            "db_files": db_info["matches"],
            "fst_files": fst_info["matches"],
        },
        "analysis": analysis,
        "next_steps": build_next_steps(failure_type, mode, analysis, preconditions),
        "human_summary": build_human_summary(failure_type, mode, address, analysis),
    }

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
