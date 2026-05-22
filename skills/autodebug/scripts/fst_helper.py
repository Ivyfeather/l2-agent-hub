#!/usr/bin/env python3

import ctypes
import math
import re
import subprocess
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
VENDOR_FST_DIR = SKILL_ROOT / "vendor" / "fst"
LIB_PATH = VENDOR_FST_DIR / "libfstapi.so"


class FstHierScope(ctypes.Structure):
    _fields_ = [
        ("typ", ctypes.c_ubyte),
        ("name", ctypes.c_char_p),
        ("component", ctypes.c_char_p),
        ("name_length", ctypes.c_uint32),
        ("component_length", ctypes.c_uint32),
    ]


class FstHierVar(ctypes.Structure):
    _fields_ = [
        ("typ", ctypes.c_ubyte),
        ("direction", ctypes.c_ubyte),
        ("svt_workspace", ctypes.c_ubyte),
        ("sdt_workspace", ctypes.c_ubyte),
        ("sxt_workspace", ctypes.c_uint),
        ("name", ctypes.c_char_p),
        ("length", ctypes.c_uint32),
        ("handle", ctypes.c_uint32),
        ("name_length", ctypes.c_uint32),
        ("is_alias", ctypes.c_uint, 1),
    ]


class FstHierAttr(ctypes.Structure):
    _fields_ = [
        ("typ", ctypes.c_ubyte),
        ("subtype", ctypes.c_ubyte),
        ("name", ctypes.c_char_p),
        ("arg", ctypes.c_uint64),
        ("arg_from_name", ctypes.c_uint64),
        ("name_length", ctypes.c_uint32),
    ]


class FstHierUnion(ctypes.Union):
    _fields_ = [
        ("scope", FstHierScope),
        ("var", FstHierVar),
        ("attr", FstHierAttr),
    ]


class FstHier(ctypes.Structure):
    _fields_ = [
        ("htyp", ctypes.c_ubyte),
        ("u", FstHierUnion),
    ]


FST_HT_SCOPE = 0
FST_HT_UPSCOPE = 1
FST_HT_VAR = 2


def ensure_libfstapi():
    if LIB_PATH.exists():
        return LIB_PATH

    compile_cmd = [
        "cc",
        "-shared",
        "-fPIC",
        "-O2",
        "-I",
        str(VENDOR_FST_DIR),
        '-DFST_CONFIG_INCLUDE="fstapi.h"',
        str(VENDOR_FST_DIR / "fstapi.c"),
        str(VENDOR_FST_DIR / "fstext.c"),
        str(VENDOR_FST_DIR / "fastlz.c"),
        str(VENDOR_FST_DIR / "lz4.c"),
        "-lz",
        "-o",
        str(LIB_PATH),
    ]
    completed = subprocess.run(compile_cmd, capture_output=True, text=True)
    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip() or "unknown compiler error"
        raise RuntimeError(f"failed to build bundled libfstapi.so: {message}")
    return LIB_PATH


def _load_lib():
    lib_path = ensure_libfstapi()
    lib = ctypes.CDLL(str(lib_path))
    lib.fstReaderOpen.argtypes = [ctypes.c_char_p]
    lib.fstReaderOpen.restype = ctypes.c_void_p
    lib.fstReaderClose.argtypes = [ctypes.c_void_p]
    lib.fstReaderClose.restype = None
    lib.fstReaderIterateHierRewind.argtypes = [ctypes.c_void_p]
    lib.fstReaderIterateHierRewind.restype = ctypes.c_int
    lib.fstReaderIterateHier.argtypes = [ctypes.c_void_p]
    lib.fstReaderIterateHier.restype = ctypes.POINTER(FstHier)
    return lib


def _decode_c_string(raw):
    if not raw:
        return ""
    return ctypes.cast(raw, ctypes.c_char_p).value.decode("utf-8", errors="replace")


def extract_cache_params_fast(fst_path):
    targets = {
        "tag": "slices_0.mainPipe.task_s3_bits_tag",
        "set": "slices_0.mainPipe.task_s3_bits_set",
    }
    bank_sig_pattern = re.compile(r"l2.*auto_in_(\d+)_a_valid")

    lib = _load_lib()
    fst = lib.fstReaderOpen(str(fst_path).encode())
    if not fst:
        raise RuntimeError(f"unable to open FST: {fst_path}")

    params = {}
    found_targets = 0
    bank_ids = set()
    scanning_bank_scope = None

    try:
        lib.fstReaderIterateHierRewind(fst)
        cur_scope = ""
        last_scopes = []

        while True:
            if (
                found_targets == len(targets)
                and scanning_bank_scope is not None
                and not cur_scope.startswith(scanning_bank_scope)
            ):
                break

            fst_hier_ptr = lib.fstReaderIterateHier(fst)
            if not fst_hier_ptr:
                break

            fst_hier = fst_hier_ptr.contents
            if fst_hier.htyp == FST_HT_SCOPE:
                last_scopes.append(cur_scope)
                new_scope_name = _decode_c_string(fst_hier.u.scope.name)
                if cur_scope:
                    cur_scope += "."
                cur_scope += new_scope_name
            elif fst_hier.htyp == FST_HT_UPSCOPE:
                if last_scopes:
                    cur_scope = last_scopes.pop()
            elif fst_hier.htyp == FST_HT_VAR:
                raw_var_name = _decode_c_string(fst_hier.u.var.name)
                base_var_name = raw_var_name.split("[")[0].strip()
                full_name_clean = f"{cur_scope}.{base_var_name}" if cur_scope else base_var_name

                for key, suffix in targets.items():
                    if key not in params and full_name_clean.endswith(suffix):
                        params[key] = {
                            "bits": int(fst_hier.u.var.length),
                            "handle": int(fst_hier.u.var.handle),
                            "full_name": full_name_clean,
                        }
                        found_targets += 1

                match = bank_sig_pattern.search(full_name_clean)
                if match:
                    if scanning_bank_scope is None:
                        scanning_bank_scope = cur_scope
                    if cur_scope == scanning_bank_scope:
                        bank_ids.add(int(match.group(1)))
        results = {}
        if "tag" in params:
            results["tagBits"] = params["tag"]["bits"]
            results["tagSignal"] = params["tag"]["full_name"]
        if "set" in params:
            results["setBits"] = params["set"]["bits"]
            results["setSignal"] = params["set"]["full_name"]

        if bank_ids:
            num_banks = len(bank_ids)
            rounded = math.log2(num_banks)
            if int(rounded) != rounded:
                raise RuntimeError(f"bank signal count is not a power of two: {num_banks}")
            results["bankBits"] = int(rounded)
            results["bankCount"] = num_banks
            results["bankIds"] = sorted(bank_ids)

        if "tagBits" not in results or "setBits" not in results:
            raise RuntimeError("failed to infer tag/set signals from FST hierarchy")
        return results
    finally:
        lib.fstReaderClose(fst)
