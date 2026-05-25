#!/usr/bin/env python3

import math
import re

try:
    from pylibfst import ffi, helpers, lib
except ImportError as exc:
    raise RuntimeError(
        "pylibfst is required for FST hierarchy analysis. "
        "Install it with the repository install.sh prompt or run "
        "`python3 -m pip install pylibfst`."
    ) from exc


def extract_cache_params_fast(fst_path):
    targets = {
        "tag": "slices_0.mainPipe.task_s3_bits_tag",
        "set": "slices_0.mainPipe.task_s3_bits_set",
    }
    bank_sig_pattern = re.compile(r"l2.*auto_in_(\d+)_a_valid")

    fst = lib.fstReaderOpen(str(fst_path).encode())
    if fst == ffi.NULL:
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

            fst_hier = lib.fstReaderIterateHier(fst)
            if fst_hier == ffi.NULL:
                break

            if fst_hier.htyp == lib.FST_HT_SCOPE:
                last_scopes.append(cur_scope)
                new_scope_name = helpers.string(fst_hier.u.scope.name)
                if cur_scope:
                    cur_scope += "."
                cur_scope += new_scope_name
            elif fst_hier.htyp == lib.FST_HT_UPSCOPE:
                if last_scopes:
                    cur_scope = last_scopes.pop()
            elif fst_hier.htyp == lib.FST_HT_VAR:
                raw_var_name = helpers.string(fst_hier.u.var.name)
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
