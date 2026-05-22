"""MCP server for FST waveform queries.

Inputs:
- JSON-RPC 2.0 requests over stdin
- Tools accept `fst_path` to select the active FST file

Outputs:
- JSON-RPC 2.0 responses over stdout
- Tool results are returned as JSON text blocks

Dependencies:
- Python 3.8+
- pylibfst available in the active environment
"""

from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
import json
import sys
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pylibfst import ffi, helpers, lib


DEFAULT_PROTOCOL_VERSION = "2024-11-05"
DEFAULT_SERVER_INFO = {"name": "fst-mcp-server", "version": "0.1.0"}


class FstError(RuntimeError):
    """Raised when FST operations fail."""


@dataclass
class SignalInfo:
    name: str
    length: int
    handle: int


class FstSession:
    """Stateful FST reader with cached hierarchy and timestamps."""

    def __init__(self) -> None:
        self._fst = None
        self._fst_path: Optional[str] = None
        self._scopes: List[str] = []
        self._signals_by_name: Dict[str, SignalInfo] = {}
        self._signals_by_handle: Dict[int, SignalInfo] = {}
        self._aliases_by_handle: Dict[int, List[str]] = {}
        self._metadata: Optional[Dict[str, Any]] = None
        self._timestamps: Optional[List[int]] = None
        self._transitions_by_handle: Dict[int, List[Tuple[int, str]]] = {}
        self._transition_times_by_handle: Dict[int, List[int]] = {}

    def open_fst(self, fst_path: str) -> None:
        if self._fst is not None and fst_path == self._fst_path:
            return
        self.close()
        fst = lib.fstReaderOpen(fst_path.encode("utf-8"))
        if fst == ffi.NULL:
            raise FstError(f"Unable to open FST file: {fst_path}")
        self._fst = fst
        self._fst_path = fst_path
        scopes, signals = helpers.get_scopes_signals2(fst)
        self._scopes = scopes
        self._signals_by_name = {
            name: SignalInfo(info.name, info.length, info.handle)
            for name, info in signals.by_name.items()
        }
        self._signals_by_handle = {
            int(handle): SignalInfo(info.name, info.length, info.handle)
            for handle, info in signals.by_handle.items()
        }
        self._aliases_by_handle = {}
        for name, info in signals.by_name.items():
            self._aliases_by_handle.setdefault(int(info.handle), []).append(name)
        self._metadata = self._build_metadata()
        self._timestamps = None
        self._transitions_by_handle = {}
        self._transition_times_by_handle = {}

    def close(self) -> None:
        if self._fst is not None:
            lib.fstReaderClose(self._fst)
        self._fst = None
        self._fst_path = None
        self._scopes = []
        self._signals_by_name = {}
        self._signals_by_handle = {}
        self._aliases_by_handle = {}
        self._metadata = None
        self._timestamps = None
        self._transitions_by_handle = {}
        self._transition_times_by_handle = {}

    def ensure_open(self, fst_path: Optional[str]) -> None:
        if fst_path:
            self.open_fst(fst_path)
        if self._fst is None:
            raise FstError("No FST is open. Provide fst_path or call open_fst.")

    def describe_fst(self) -> Dict[str, Any]:
        if self._metadata is None:
            raise FstError("No FST is open.")
        return dict(self._metadata)

    def list_scopes(self, pattern: Optional[str]) -> List[str]:
        if not pattern:
            return list(self._scopes)
        lowered = pattern.lower()
        return [scope for scope in self._scopes if lowered in scope.lower()]

    def list_signals(
        self, scope: Optional[str], pattern: Optional[str], limit: int
    ) -> List[Dict[str, Any]]:
        if scope:
            scope_prefix = scope + "."
        else:
            scope_prefix = ""
        lowered = pattern.lower() if pattern else None
        results = []
        for signal in self._signals_by_name.values():
            if scope_prefix and not signal.name.startswith(scope_prefix):
                continue
            if lowered and lowered not in signal.name.lower():
                continue
            results.append(
                {"name": signal.name, "length": signal.length, "handle": signal.handle}
            )
            if len(results) >= limit:
                break
        return results

    def get_signal_info(self, signal_name: str) -> Dict[str, Any]:
        signal = self._require_signal(signal_name)
        handle = int(signal.handle)
        aliases = list(self._aliases_by_handle.get(handle, [signal.name]))
        return {
            "matched_name": signal_name,
            "canonical_name": self._signals_by_handle[handle].name,
            "length": signal.length,
            "handle": handle,
            "alias_count": len(aliases),
            "aliases": aliases,
        }

    def get_value(self, signal_name: str, time: int) -> Dict[str, Any]:
        signal = self._require_signal(signal_name)
        buf = ffi.new("char[512]")
        value = helpers.string(
            lib.fstReaderGetValueFromHandleAtTime(self._fst, time, signal.handle, buf)
        )
        return {"time": int(time), "value": value}

    def get_range(
        self,
        signal_name: str,
        start: int,
        end: int,
        max_points: int,
    ) -> List[Dict[str, Any]]:
        if start > end:
            raise FstError("start must be <= end")
        signal = self._require_signal(signal_name)
        timestamps = self._get_timestamps()
        selected = [t for t in timestamps if start <= t <= end]
        sampled = _downsample(selected, max_points)
        buf = ffi.new("char[512]")
        values = []
        for time in sampled:
            value = helpers.string(
                lib.fstReaderGetValueFromHandleAtTime(
                    self._fst, time, signal.handle, buf
                )
            )
            values.append({"time": int(time), "value": value})
        return values

    def get_transitions(
        self,
        signal_name: str,
        start: int,
        end: int,
        max_points: int,
    ) -> Dict[str, Any]:
        if start > end:
            raise FstError("start must be <= end")
        signal = self._require_signal(signal_name)
        selected = self._select_transitions(signal, start, end)
        sampled = _downsample(selected, max_points)
        return {
            "signal": signal_name,
            "handle": int(signal.handle),
            "start": int(start),
            "end": int(end),
            "start_value": self.get_value(signal_name, start)["value"],
            "end_value": self.get_value(signal_name, end)["value"],
            "total_count": len(selected),
            "count": len(sampled),
            "truncated": len(sampled) < len(selected),
            "transitions": [
                {"time": int(time), "value": value} for time, value in sampled
            ],
        }

    def find_edges(
        self,
        signal_name: str,
        start: int,
        end: int,
        edge: str,
        max_points: int,
    ) -> List[int]:
        if start > end:
            raise FstError("start must be <= end")
        signal = self._require_signal(signal_name)
        transitions = self._select_transitions(signal, start, end)
        if not transitions:
            return []
        matches: List[int] = []
        previous = self._value_before_time(signal_name, start)
        for time, current in transitions:
            if _edge_match(previous, current, edge):
                matches.append(int(time))
            previous = current
        return _downsample(matches, max_points)

    def find_when(
        self,
        conditions: List[Dict[str, Any]],
        logic: str,
        start: int,
        end: int,
        max_points: int,
    ) -> List[int]:
        if start > end:
            raise FstError("start must be <= end")
        if not conditions:
            raise FstError("conditions must not be empty")
        logic_norm = logic.lower()
        if logic_norm not in {"and", "or"}:
            raise FstError("logic must be 'and' or 'or'")
        timestamps = self._get_timestamps()
        selected = [t for t in timestamps if start <= t <= end]
        sampled = _downsample(selected, max_points * 5)
        buf = ffi.new("char[512]")
        matches: List[int] = []
        for time in sampled:
            results = []
            for cond in conditions:
                signal_name = cond.get("signal")
                operator = cond.get("op", "==")
                expected = str(cond.get("value", ""))
                signal = self._signals_by_name.get(signal_name)
                if signal is None:
                    raise FstError(f"Unknown signal: {signal_name}")
                value = helpers.string(
                    lib.fstReaderGetValueFromHandleAtTime(
                        self._fst, time, signal.handle, buf
                    )
                )
                results.append(_compare(value, operator, expected))
            if (logic_norm == "and" and all(results)) or (
                logic_norm == "or" and any(results)
            ):
                matches.append(int(time))
        return _downsample(matches, max_points)

    def _get_timestamps(self) -> List[int]:
        if self._timestamps is not None:
            return self._timestamps
        lib.fstReaderSetFacProcessMaskAll(self._fst)
        timestamps = lib.fstReaderGetTimestamps(self._fst)
        values = [int(timestamps.val[i]) for i in range(timestamps.nvals)]
        lib.fstReaderFreeTimestamps(timestamps)
        self._timestamps = values
        return values

    def _build_metadata(self) -> Dict[str, Any]:
        timescale_exponent = int(lib.fstReaderGetTimescale(self._fst))
        return {
            "fst_path": self._fst_path,
            "version": helpers.string(lib.fstReaderGetVersionString(self._fst)),
            "date": helpers.string(lib.fstReaderGetDateString(self._fst)),
            "file_type": int(lib.fstReaderGetFileType(self._fst)),
            "var_count": int(lib.fstReaderGetVarCount(self._fst)),
            "scope_count": int(lib.fstReaderGetScopeCount(self._fst)),
            "alias_count": int(lib.fstReaderGetAliasCount(self._fst)),
            "start_time": int(lib.fstReaderGetStartTime(self._fst)),
            "end_time": int(lib.fstReaderGetEndTime(self._fst)),
            "timescale_exponent": timescale_exponent,
            "timescale": _format_timescale(timescale_exponent),
            "timezero": int(lib.fstReaderGetTimezero(self._fst)),
            "value_change_section_count": int(
                lib.fstReaderGetValueChangeSectionCount(self._fst)
            ),
            "scope_names": len(self._scopes),
            "signal_names": len(self._signals_by_name),
            "unique_handles": len(self._signals_by_handle),
        }

    def _require_signal(self, signal_name: str) -> SignalInfo:
        signal = self._signals_by_name.get(signal_name)
        if signal is None:
            raise FstError(f"Unknown signal: {signal_name}")
        return signal

    def _get_signal_transitions(self, signal: SignalInfo) -> List[Tuple[int, str]]:
        handle = int(signal.handle)
        cached = self._transitions_by_handle.get(handle)
        if cached is not None:
            return cached

        transitions: List[Tuple[int, str]] = []

        def _on_value_change(_user_data: Any, time: int, facidx: int, value: Any) -> None:
            if int(facidx) != handle:
                return
            transitions.append((int(time), helpers.string(value)))

        lib.fstReaderClrFacProcessMaskAll(self._fst)
        lib.fstReaderSetFacProcessMask(self._fst, handle)
        try:
            helpers.fstReaderIterBlocks(self._fst, _on_value_change)
        finally:
            lib.fstReaderClrFacProcessMaskAll(self._fst)
            lib.fstReaderSetFacProcessMaskAll(self._fst)

        self._transitions_by_handle[handle] = transitions
        self._transition_times_by_handle[handle] = [time for time, _ in transitions]
        return transitions

    def _select_transitions(
        self, signal: SignalInfo, start: int, end: int
    ) -> List[Tuple[int, str]]:
        transitions = self._get_signal_transitions(signal)
        times = self._transition_times_by_handle[int(signal.handle)]
        left = bisect_left(times, start)
        right = bisect_right(times, end)
        return transitions[left:right]

    def _value_before_time(self, signal_name: str, time: int) -> str:
        if time <= 0:
            return self.get_value(signal_name, 0)["value"]
        return self.get_value(signal_name, time - 1)["value"]


class JsonRpcServer:
    """Minimal JSON-RPC server for MCP tool calls."""

    def __init__(self) -> None:
        self._session = FstSession()
        self._tools = _build_tools(self._session)

    def serve(self) -> None:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                response = self._handle_request(request)
            except Exception as exc:  # pragma: no cover - defensive
                response = _error_response(None, -32603, str(exc))
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()

    def _handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = request.get("method")
        request_id = request.get("id")
        if method == "initialize":
            result = {
                "protocolVersion": DEFAULT_PROTOCOL_VERSION,
                "serverInfo": DEFAULT_SERVER_INFO,
                "capabilities": {"tools": {}},
            }
            return _result_response(request_id, result)
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            result = {"tools": [tool["definition"] for tool in self._tools.values()]}
            return _result_response(request_id, result)
        if method == "tools/call":
            params = request.get("params", {})
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            tool = self._tools.get(tool_name)
            if tool is None:
                return _error_response(request_id, -32601, f"Unknown tool: {tool_name}")
            try:
                output = tool["handler"](**arguments)
            except Exception as exc:
                return _result_response(
                    request_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {"error": str(exc)}, ensure_ascii=False
                                ),
                            }
                        ],
                        "isError": True,
                    },
                )
            return _result_response(
                request_id,
                {
                    "content": [
                        {"type": "text", "text": json.dumps(output, ensure_ascii=False)}
                    ]
                },
            )
        return _error_response(request_id, -32601, f"Unknown method: {method}")


def _build_tools(session: FstSession) -> Dict[str, Dict[str, Any]]:
    return {
        "open_fst": {
            "definition": {
                "name": "open_fst",
                "description": "Open an FST file and cache its hierarchy.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"fst_path": {"type": "string"}},
                    "required": ["fst_path"],
                },
            },
            "handler": lambda fst_path: _tool_open_fst(session, fst_path),
        },
        "describe_fst": {
            "definition": {
                "name": "describe_fst",
                "description": "Return metadata and timing information for the open FST.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"fst_path": {"type": "string"}},
                },
            },
            "handler": lambda fst_path=None: _tool_describe_fst(session, fst_path),
        },
        "list_scopes": {
            "definition": {
                "name": "list_scopes",
                "description": "List scopes, optionally filtered by substring.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "pattern": {"type": "string"},
                    },
                },
            },
            "handler": lambda fst_path=None, pattern=None: _tool_list_scopes(
                session, fst_path, pattern
            ),
        },
        "list_signals": {
            "definition": {
                "name": "list_signals",
                "description": "List signals under a scope, optionally filtered.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "scope": {"type": "string"},
                        "pattern": {"type": "string"},
                        "limit": {"type": "integer", "default": 2000},
                    },
                },
            },
            "handler": lambda fst_path=None, scope=None, pattern=None, limit=2000: (
                _tool_list_signals(session, fst_path, scope, pattern, limit)
            ),
        },
        "get_value": {
            "definition": {
                "name": "get_value",
                "description": "Get a signal value at a specific time.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "signal": {"type": "string"},
                        "time": {"type": "integer"},
                    },
                    "required": ["signal", "time"],
                },
            },
            "handler": lambda fst_path=None, signal=None, time=None: _tool_get_value(
                session, fst_path, signal, time
            ),
        },
        "get_signal_info": {
            "definition": {
                "name": "get_signal_info",
                "description": "Return signal metadata plus all alias names sharing the same handle.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "signal": {"type": "string"},
                    },
                    "required": ["signal"],
                },
            },
            "handler": lambda fst_path=None, signal=None: _tool_get_signal_info(
                session, fst_path, signal
            ),
        },
        "get_range": {
            "definition": {
                "name": "get_range",
                "description": "Get sampled signal values within a time range.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "signal": {"type": "string"},
                        "start": {"type": "integer"},
                        "end": {"type": "integer"},
                        "max_points": {"type": "integer", "default": 2000},
                    },
                    "required": ["signal", "start", "end"],
                },
            },
            "handler": lambda fst_path=None, signal=None, start=None, end=None, max_points=2000: (
                _tool_get_range(session, fst_path, signal, start, end, max_points)
            ),
        },
        "get_transitions": {
            "definition": {
                "name": "get_transitions",
                "description": "Get exact signal transitions within a time range.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "signal": {"type": "string"},
                        "start": {"type": "integer"},
                        "end": {"type": "integer"},
                        "max_points": {"type": "integer", "default": 2000},
                    },
                    "required": ["signal", "start", "end"],
                },
            },
            "handler": lambda fst_path=None, signal=None, start=None, end=None, max_points=2000: (
                _tool_get_transitions(session, fst_path, signal, start, end, max_points)
            ),
        },
        "find_edges": {
            "definition": {
                "name": "find_edges",
                "description": "Find exact edges within a time range.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "signal": {"type": "string"},
                        "start": {"type": "integer"},
                        "end": {"type": "integer"},
                        "edge": {
                            "type": "string",
                            "enum": ["any", "rising", "falling"],
                            "default": "any",
                        },
                        "max_points": {"type": "integer", "default": 2000},
                    },
                    "required": ["signal", "start", "end"],
                },
            },
            "handler": lambda fst_path=None, signal=None, start=None, end=None, edge="any", max_points=2000: (
                _tool_find_edges(session, fst_path, signal, start, end, edge, max_points)
            ),
        },
        "find_when": {
            "definition": {
                "name": "find_when",
                "description": "Find times when conditions are satisfied.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "fst_path": {"type": "string"},
                        "conditions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "signal": {"type": "string"},
                                    "op": {
                                        "type": "string",
                                        "enum": ["==", "!=", "contains"],
                                        "default": "==",
                                    },
                                    "value": {"type": "string"},
                                },
                                "required": ["signal", "value"],
                            },
                        },
                        "logic": {
                            "type": "string",
                            "enum": ["and", "or"],
                            "default": "and",
                        },
                        "start": {"type": "integer"},
                        "end": {"type": "integer"},
                        "max_points": {"type": "integer", "default": 2000},
                    },
                    "required": ["conditions", "start", "end"],
                },
            },
            "handler": lambda fst_path=None, conditions=None, logic="and", start=None, end=None, max_points=2000: (
                _tool_find_when(session, fst_path, conditions, logic, start, end, max_points)
            ),
        },
    }


def _tool_open_fst(session: FstSession, fst_path: str) -> Dict[str, Any]:
    session.open_fst(fst_path)
    metadata = session.describe_fst()
    return {
        "fst_path": fst_path,
        "scopes": metadata["scope_names"],
        "signals": metadata["signal_names"],
        "start_time": metadata["start_time"],
        "end_time": metadata["end_time"],
        "timescale": metadata["timescale"],
    }


def _tool_describe_fst(
    session: FstSession, fst_path: Optional[str]
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    return session.describe_fst()


def _tool_list_scopes(session: FstSession, fst_path: Optional[str], pattern: Optional[str]) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    scopes = session.list_scopes(pattern)
    return {"count": len(scopes), "scopes": scopes}


def _tool_list_signals(
    session: FstSession,
    fst_path: Optional[str],
    scope: Optional[str],
    pattern: Optional[str],
    limit: int,
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    signals = session.list_signals(scope, pattern, limit)
    return {"count": len(signals), "signals": signals}


def _tool_get_value(
    session: FstSession, fst_path: Optional[str], signal: str, time: int
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    return session.get_value(signal, int(time))


def _tool_get_signal_info(
    session: FstSession, fst_path: Optional[str], signal: str
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    return session.get_signal_info(signal)


def _tool_get_range(
    session: FstSession,
    fst_path: Optional[str],
    signal: str,
    start: int,
    end: int,
    max_points: int,
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    values = session.get_range(signal, int(start), int(end), int(max_points))
    return {"count": len(values), "values": values}


def _tool_get_transitions(
    session: FstSession,
    fst_path: Optional[str],
    signal: str,
    start: int,
    end: int,
    max_points: int,
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    return session.get_transitions(signal, int(start), int(end), int(max_points))


def _tool_find_edges(
    session: FstSession,
    fst_path: Optional[str],
    signal: str,
    start: int,
    end: int,
    edge: str,
    max_points: int,
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    times = session.find_edges(signal, int(start), int(end), edge, int(max_points))
    return {"count": len(times), "times": times}


def _tool_find_when(
    session: FstSession,
    fst_path: Optional[str],
    conditions: List[Dict[str, Any]],
    logic: str,
    start: int,
    end: int,
    max_points: int,
) -> Dict[str, Any]:
    session.ensure_open(fst_path)
    times = session.find_when(conditions, logic, int(start), int(end), int(max_points))
    return {"count": len(times), "times": times}


def _edge_match(previous: str, current: str, edge: str) -> bool:
    if edge == "any":
        return previous != current
    prev_bit = _normalize_bit(previous)
    curr_bit = _normalize_bit(current)
    if prev_bit is None or curr_bit is None:
        return False
    if edge == "rising":
        return prev_bit == "0" and curr_bit == "1"
    if edge == "falling":
        return prev_bit == "1" and curr_bit == "0"
    return False


def _normalize_bit(value: str) -> Optional[str]:
    value = value.strip()
    if value in {"0", "1"}:
        return value
    if value.lower() in {"b0", "b1"}:
        return value[-1]
    return None


def _compare(actual: str, operator: str, expected: str) -> bool:
    if operator == "==":
        return actual == expected
    if operator == "!=":
        return actual != expected
    if operator == "contains":
        return expected in actual
    raise FstError(f"Unsupported operator: {operator}")


def _downsample(values: Iterable[Any], max_points: int) -> List[Any]:
    values_list = list(values)
    if max_points <= 0:
        return values_list
    if len(values_list) <= max_points:
        return values_list
    if max_points == 1:
        return [values_list[0]]
    last_index = len(values_list) - 1
    indices = {
        round((last_index * index) / (max_points - 1))
        for index in range(max_points)
    }
    return [values_list[index] for index in sorted(indices)]


def _format_timescale(exponent: int) -> str:
    return f"1e{exponent}s"


def _result_response(request_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error_response(request_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def run_stdio_server() -> None:
    server = JsonRpcServer()
    server.serve()


def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FST MCP server (stdio JSON-RPC)")
    parser.add_argument("--fst", dest="fst_path", help="default FST path to open")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)
    server = JsonRpcServer()
    if args.fst_path:
        server._session.open_fst(args.fst_path)
    server.serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
