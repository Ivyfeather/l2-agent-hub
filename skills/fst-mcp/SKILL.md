---
name: fst-mcp
description: "MCP server for FST waveform queries, providing tools for exploring scopes, signals, transitions, and values from FST files. Use this skill when you need to configure an MCP server for waveform analysis."
---

# FST MCP Server

This directory contains an MCP server that provides tools for querying FST waveform files.

## Installation

To use this MCP server, ensure you have the required dependencies:

```bash
pip install -r requirements-mcp.txt
```

You must also have `pylibfst` installed or in your `PYTHONPATH`.

## Features

The server provides the following tools via MCP:

- `open_fst`: Open an FST file.
- `describe_fst`: Get timescale, start/end time, and total signals.
- `list_scopes`: List available hierarchy scopes.
- `list_signals`: List available signals in a scope matching a pattern.
- `get_signal_info`: Get signal handle, width, direction, and type.
- `get_value`: Get the string value of a signal at a specific time.
- `get_range`: Get an array of time/value changes for a signal within a given time range.
- `get_transitions`: Get the value transitions of a signal.
- `find_edges`: Query times where a signal transitions.
- `find_when`: Query times where a signal meets a specific structural condition (e.g., `value == 1`).

## Usage

This MCP server communicates over standard input/output (stdio JSON-RPC). 
To add it to your MCP client or VS Code settings, you can configure the python executable to invoke `fst_mcp_server/server.py`.

```json
{
  "mcpServers": {
    "fst-mcp": {
      "command": "python",
      "args": ["<path-to-this-repo>/skills/fst-mcp/fst_mcp_server/server.py"]
    }
  }
}
```
