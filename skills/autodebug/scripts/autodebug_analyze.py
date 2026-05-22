#!/usr/bin/env python3

import argparse
import json
import re
import sqlite3
import sys
from collections import deque
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from fst_helper import extract_cache_params_fast  # noqa: E402


def find_single_file(work_dir: Path, suffix: str):
    matches = sorted(path.resolve() for path in work_dir.rglob(f"*{suffix}") if path.is_file())
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one {suffix} file under {work_dir}, found {len(matches)}")
    return matches[0]


def decode_address(hex_addr, cache_params, offset_bits=6):
    addr = int(hex_addr, 16)
    bank_bits = cache_params.get("bankBits", 0)
    set_bits = cache_params.get("setBits", 0)
    tag_bits = cache_params.get("tagBits", 0)

    bank = (addr >> offset_bits) & ((1 << bank_bits) - 1 if bank_bits else 0)
    set_val = (addr >> (offset_bits + bank_bits)) & ((1 << set_bits) - 1 if set_bits else 0)
    tag = (addr >> (offset_bits + bank_bits + set_bits)) & ((1 << tag_bits) - 1 if tag_bits else 0)

    return {
        "tag": tag,
        "set": set_val,
        "bank": bank,
        "tagBits": tag_bits,
        "setBits": set_bits,
        "bankBits": bank_bits,
        "offsetBits": offset_bits,
    }


def fetch_rows(conn, query, params=()):
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    rows = cur.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def table_exists(conn, table_name):
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def query_db_transactions(db_path: Path, hex_addr: str):
    conn = sqlite3.connect(db_path)
    try:
        if not table_exists(conn, "TLLog"):
            return []
        addr = int(hex_addr, 16)
        return fetch_rows(
            conn,
            "SELECT rowid AS __rowid__, * FROM TLLog WHERE ADDRESS=? ORDER BY rowid",
            (addr,),
        )
    finally:
        conn.close()


def query_mp_transactions(db_path: Path, bank: int, sset: int):
    conn = sqlite3.connect(db_path)
    try:
        if not table_exists(conn, "L2MP"):
            return []
        site_name = f"L20_{bank}"
        return fetch_rows(
            conn,
            "SELECT rowid AS __rowid__, * FROM L2MP WHERE SITE=? AND SSET=? ORDER BY rowid",
            (site_name, sset),
        )
    finally:
        conn.close()


def fmt_hex(value, width=None):
    iv = _to_int(value)
    if iv is None:
        return "-"
    if width is None:
        return f"0x{iv:x}"
    return f"{iv:0{width}x}"


def tllog_channel_name(channel):
    return {0: "A", 1: "B", 2: "C", 3: "D", 4: "E", 5: "M"}.get(channel, f"CH{channel}")


def tllog_opcode_name(channel, opcode):
    tables = {
        0: ["PutFullData", "PutPartialData", "ArithmeticData", "LogicalData", "Get", "Hint", "AcquireBlock", "AcquirePerm"],
        1: ["PutFullData", "PutPartialData", "ArithmeticData", "LogicalData", "Get", "Hint", "Probe"],
        2: ["AccessAck", "AccessAckData", "HintAck", "Invalid Opcode", "ProbeAck", "ProbeAckData", "Release", "ReleaseData"],
        3: ["AccessAck", "AccessAckData", "HintAck", "Invalid Opcode", "Grant", "GrantData", "ReleaseAck"],
        4: ["GrantAck"],
        5: ["MatrixData"],
    }
    ops = tables.get(channel, [])
    if 0 <= opcode < len(ops):
        return ops[opcode]
    return f"OP{opcode}"


def tllog_param_name(channel, param):
    grow = ["Grow", "NtoB_Grow", "NtoT_Grow", "BtoT"]
    cap = ["Cap", "toT_Cap", "toB_Cap", "toN"]
    report = ["Shrink", "TtoB_Shrink", "TtoN_Shrink", "BtoN_Shrink", "TotT_Report", "BtoB_Report", "NtoN"]
    if channel == 0 and 0 <= param < len(grow):
        return grow[param]
    if channel in {1, 3} and 0 <= param < len(cap):
        return cap[param]
    if channel == 2 and 0 <= param < len(report):
        return report[param]
    if channel == 5:
        return ""
    return "Reserved"


def convert_tllog_row(row):
    channel = _to_int(row.get("CHANNEL"))
    opcode = _to_int(row.get("OPCODE"))
    param = _to_int(row.get("PARAM"))
    sink = _to_int(row.get("SINK"))
    source = _to_int(row.get("SOURCE"))
    stamp = row.get("STAMP", row.get("TIME", row.get("CYCLE", "-")))
    site = row.get("SITE", row.get("NODE", "-"))
    return (
        f"{str(stamp):>6} "
        f"{str(site):<14} "
        f"{tllog_channel_name(channel):<2} "
        f"{tllog_opcode_name(channel, opcode):<14} "
        f"{tllog_param_name(channel, param):<12} "
        f"{sink if sink is not None else '-':>3} "
        f"{source if source is not None else '-':>3} "
        f"{fmt_hex(row.get('ADDRESS'), 8)} "
        f"{fmt_hex(row.get('DATA_0') or row.get('DATA') or row.get('DATA_1'), 16)} "
        f"user: {fmt_hex(row.get('USER'))} "
        f"echo: {fmt_hex(row.get('ECHO'))}"
    )


def mp_channel_name(channel):
    return {1: "A", 2: "B", 4: "C"}.get(channel, f"CH{channel}")


def mp_opcode_name(channel, opcode, mshr_task):
    a_op = ["PutFullData", "PutPartialData", "ArithmeticData", "LogicalData", "Get", "Hint", "AcquireBlock", "AcquirePerm"]
    b_op = ["PutFullData", "PutPartialData", "ArithmeticData", "LogicalData", "Get", "Hint", "Probe"]
    c_op = ["AccessAck", "AccessAckData", "HintAck", "Invalid Opcode", "ProbeAck", "ProbeAckData", "Release", "ReleaseData"]
    d_op = ["AccessAck", "AccessAckData", "HintAck", "Invalid Opcode", "Grant", "GrantData", "ReleaseAck"]
    msa_op = [None, "AccessAckData", "HintAck", None, "Grant", "GrantData", "Release", "ReleaseData"]
    if mshr_task == 0:
        table = {1: a_op, 2: b_op, 4: c_op}.get(channel, [])
    else:
        table = {1: msa_op, 2: c_op}.get(channel, [])
    idx = opcode + 1
    if 0 <= idx < len(table) and table[idx] is not None:
        return table[idx]
    return f"OP{opcode}"


def task_name(mshr_task):
    return "Chn " if mshr_task == 0 else "Mshr"


def fulladdr_tltest(tag, sset, bank):
    return (tag * (2 ** (3 + 9)) + (sset * (2 ** 3)) + bank) * 64


def convert_mp_row(row):
    site = str(row.get("SITE", "-"))
    match = re.search(r"(\d+)$", site)
    bank = int(match.group(1)) if match else 0
    tag = _to_int(row.get("TAG")) or 0
    sset = _to_int(row.get("SSET")) or 0
    channel = _to_int(row.get("CHANNEL")) or -1
    opcode = _to_int(row.get("OPCODE")) or -1
    mshr_task = _to_int(row.get("MSHRTASK")) or 0
    addr = fulladdr_tltest(tag, sset, bank)
    return (
        f"{str(row.get('STAMP', '-')):>6} "
        f"{site:<10} "
        f"{task_name(mshr_task):<4} "
        f"{mp_channel_name(channel):<2} "
        f"{mp_opcode_name(channel, opcode, mshr_task):>14} | "
        f"{tag:6x} {sset:6x} {addr:12x} "
        f"|DIR {(_to_int(row.get('DIRHIT')) or 0)} {(_to_int(row.get('DIRWAY')) or 0)} "
        f"|ALLOC {(_to_int(row.get('ALLOCVALID')) or 0)} {(_to_int(row.get('ALLOCPTR')) or 0):2d} "
        f"|MSHRID {(_to_int(row.get('MSHRID')) or 0):2d} "
        f"|METAW {(_to_int(row.get('METAWVALID')) or 0)} {(_to_int(row.get('METAWWAY')) or 0)} "
        f"|RMW {(_to_int(row.get('RMW')) or 0)}"
    )


def _find_column(columns, candidates):
    lower_map = {col.lower(): col for col in columns}
    for name in candidates:
        hit = lower_map.get(name.lower())
        if hit is not None:
            return hit
    return None


def _to_int(value):
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(s, 0)
    except ValueError:
        return None


def _normalize_channel(value):
    if value is None:
        return None
    if isinstance(value, int):
        return {0: "a", 1: "b", 2: "c", 3: "d", 4: "e", 5: "m"}.get(value)
    s = str(value).strip().lower()
    if s in {"a", "b", "c", "d", "e", "m"}:
        return s
    if s in {"0", "1", "2", "3", "4", "5"}:
        return _normalize_channel(int(s))
    return None


def _normalize_opcode(value):
    iv = _to_int(value)
    if iv is not None:
        return iv
    if value is None:
        return None
    return str(value).strip().lower()


def _is_release_request(opcode):
    if isinstance(opcode, int):
        return opcode in (6, 7)
    return opcode in {"release", "releasedata"}


def _is_get_request(opcode):
    if isinstance(opcode, int):
        return opcode == 4
    return opcode == "get"


def _is_probe_request(opcode):
    if isinstance(opcode, int):
        return opcode == 6
    return opcode == "probe"


def _is_probe_ack_response(opcode):
    if isinstance(opcode, int):
        return opcode in (4, 5)
    return opcode in {"probeack", "probeackdata"}


def _is_d_response(opcode):
    if isinstance(opcode, int):
        return opcode in {0, 1, 2, 4, 5, 6}
    return opcode in {"accessack", "accessackdata", "hintack", "grant", "grantdata", "releaseack"}


def _is_matrix_data_response(opcode):
    if isinstance(opcode, int):
        return opcode in {0}
    return opcode in {"matrixdata", "matrix_data"}


def _is_cute_site(site_value):
    return site_value is not None and "cute" in str(site_value).lower()


def _normalize_site(site_value):
    if site_value is None:
        return "GLOBAL"
    site = str(site_value).strip()
    if _is_cute_site(site):
        return re.sub(r"_\d+$", "", site)
    return site


def load_tllog_transactions(db_path: Path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cols = [row[1] for row in cur.execute("PRAGMA table_info(TLLog)").fetchall()]
        if not cols:
            raise RuntimeError("TLLog table missing or empty")

        col_map = {
            "time": _find_column(cols, ["TIME", "CYCLE", "TS", "TIMESTAMP"]),
            "site": _find_column(cols, ["SITE", "NODE", "L2"]),
            "channel": _find_column(cols, ["CHANNEL", "CHAN", "CHN"]),
            "opcode": _find_column(cols, ["OPCODE", "OP"]),
            "source": _find_column(cols, ["SOURCE", "SRC"]),
            "address": _find_column(cols, ["ADDRESS", "ADDR"]),
        }
        required = ["channel", "opcode", "source"]
        missing = [k for k in required if col_map[k] is None]
        if missing:
            raise RuntimeError(f"TLLog missing required columns: {', '.join(missing)}")

        order_col = col_map["time"] if col_map["time"] else "rowid"
        rows = cur.execute(f"SELECT rowid AS __rowid__, * FROM TLLog ORDER BY {order_col}, rowid").fetchall()
        return rows, col_map
    finally:
        conn.close()


def find_unmatched_tl_requests(rows, col_map):
    pending = {}
    pending_probe = {}

    def entry_key(row):
        site = row[col_map["site"]] if col_map["site"] else "GLOBAL"
        source = _to_int(row[col_map["source"]])
        return (_normalize_site(site), source)

    for row in rows:
        channel = _normalize_channel(row[col_map["channel"]])
        opcode = _normalize_opcode(row[col_map["opcode"]])
        if channel is None or opcode is None:
            continue

        key = entry_key(row)
        if key[1] is None:
            continue
        if key not in pending:
            pending[key] = {"a": deque(), "c": deque()}

        if channel == "a":
            pending[key]["a"].append(row)
            continue

        if channel == "c" and _is_release_request(opcode):
            addr_val = row[col_map["address"]] if col_map["address"] else None
            c_sig = (key, opcode, _to_int(addr_val))
            if pending[key]["c"]:
                tail_row = pending[key]["c"][-1]
                tail_opcode = _normalize_opcode(tail_row[col_map["opcode"]])
                tail_addr_val = tail_row[col_map["address"]] if col_map["address"] else None
                tail_sig = (key, tail_opcode, _to_int(tail_addr_val))
                if c_sig == tail_sig:
                    continue
            pending[key]["c"].append(row)
            continue

        if channel == "b" and _is_probe_request(opcode):
            if col_map["address"] is None:
                continue
            site = row[col_map["site"]] if col_map["site"] else "GLOBAL"
            addr = _to_int(row[col_map["address"]])
            if addr is None:
                continue
            pkey = (_normalize_site(site), addr)
            pending_probe.setdefault(pkey, deque()).append(row)
            continue

        if channel == "c" and _is_probe_ack_response(opcode):
            if col_map["address"] is None:
                continue
            site = row[col_map["site"]] if col_map["site"] else "GLOBAL"
            addr = _to_int(row[col_map["address"]])
            if addr is None:
                continue
            pkey = (_normalize_site(site), addr)
            if pkey in pending_probe and pending_probe[pkey]:
                pending_probe[pkey].popleft()
            continue

        if channel == "d" and _is_d_response(opcode):
            target = "c" if ((isinstance(opcode, int) and opcode == 6) or opcode == "releaseack") else "a"
            if pending[key][target]:
                pending[key][target].popleft()
            continue

        if channel == "m" and _is_matrix_data_response(opcode):
            if pending[key]["a"]:
                head_req = pending[key]["a"][0]
                head_opcode = _normalize_opcode(head_req[col_map["opcode"]])
                head_site = head_req[col_map["site"]] if col_map["site"] else "GLOBAL"
                if _is_get_request(head_opcode) and _is_cute_site(head_site):
                    pending[key]["a"].popleft()

    unmatched = []
    for group in pending.values():
        unmatched.extend(group["a"])
        unmatched.extend(group["c"])
    for queue in pending_probe.values():
        unmatched.extend(queue)

    unmatched.sort(
        key=lambda row: (_to_int(row[col_map["time"]]) if col_map["time"] else row["__rowid__"], row["__rowid__"])
    )
    return unmatched


def row_to_dict(row, col_map):
    data = {key: row[key] for key in row.keys()}
    if col_map["address"] and data.get(col_map["address"]) is not None:
        addr = _to_int(data[col_map["address"]])
        if addr is not None:
            data["_address_hex"] = hex(addr)
    return data


def run_addr_mode(work_dir: Path, hex_addr: str):
    db_file = find_single_file(work_dir, ".db")
    fst_file = find_single_file(work_dir, ".fst")

    tllog_rows = query_db_transactions(db_file, hex_addr)
    cache_params = extract_cache_params_fast(fst_file)
    decoded = decode_address(hex_addr, cache_params)
    mp_rows = query_mp_transactions(db_file, decoded["bank"], decoded["set"])
    pretty_tllog = [convert_tllog_row(row) for row in tllog_rows]
    pretty_mp = [convert_mp_row(row) for row in mp_rows[-20:]]

    return {
        "mode": "addr",
        "db_file": str(db_file),
        "fst_file": str(fst_file),
        "address": hex_addr,
        "cache_params": cache_params,
        "decoded_address": decoded,
        "tllog_rows": tllog_rows,
        "tllog_pretty": pretty_tllog,
        "l2mp_rows": mp_rows[-20:],
        "l2mp_pretty": pretty_mp,
        "summary": f"Found {len(tllog_rows)} TLLog rows for {hex_addr}; decoded bank={decoded['bank']} set={decoded['set']} tag=0x{decoded['tag']:x}.",
    }


def run_stall_mode(work_dir: Path):
    db_file = find_single_file(work_dir, ".db")
    rows, col_map = load_tllog_transactions(db_file)
    unmatched = find_unmatched_tl_requests(rows, col_map)
    unmatched_rows = [row_to_dict(row, col_map) for row in unmatched]
    unmatched_pretty = []
    for row in unmatched:
        as_dict = {key: row[key] for key in row.keys()}
        unmatched_pretty.append(convert_tllog_row(as_dict))
    return {
        "mode": "stall",
        "db_file": str(db_file),
        "total_rows": len(rows),
        "unmatched_count": len(unmatched_rows),
        "unmatched_rows": unmatched_rows,
        "unmatched_pretty": unmatched_pretty,
        "summary": f"Scanned {len(rows)} TLLog rows and found {len(unmatched_rows)} unmatched requests.",
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Bundled AutoDebug analyzer")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    parser_addr = subparsers.add_parser("addr", help="Address transaction analysis mode")
    parser_addr.add_argument("-p", "--path", required=True, help="Run/result directory")
    parser_addr.add_argument("-a", "--addr", required=True, help="Hex address, e.g. 0x8104df80")

    parser_err = subparsers.add_parser("err", help="Compatibility alias for addr")
    parser_err.add_argument("-p", "--path", required=True, help="Run/result directory")
    parser_err.add_argument("-a", "--addr", required=True, help="Hex address, e.g. 0x8104df80")

    parser_stall = subparsers.add_parser("stall", help="Pipeline stall analysis mode")
    parser_stall.add_argument("-p", "--path", required=True, help="Run/result directory")
    return parser.parse_args()


def main():
    args = parse_args()
    work_dir = Path(args.path).resolve()
    if not work_dir.is_dir():
        raise SystemExit(f"directory not found: {work_dir}")

    if args.mode in ("addr", "err"):
        result = run_addr_mode(work_dir, args.addr)
    else:
        result = run_stall_mode(work_dir)

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
