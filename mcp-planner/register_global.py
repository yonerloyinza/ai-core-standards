from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ConfigurationError(Exception):
    """Raised when a client configuration cannot be safely updated."""


def _remove_jsonc_comments(source: str) -> str:
    output = list(source)
    index = 0
    in_string = False
    escaped = False
    line_comment = False
    block_comment = False
    while index < len(source):
        char = source[index]
        next_char = source[index + 1] if index + 1 < len(source) else ""
        if line_comment:
            if char in "\r\n":
                line_comment = False
            else:
                output[index] = " "
        elif block_comment:
            if char == "*" and next_char == "/":
                output[index] = output[index + 1] = " "
                block_comment = False
                index += 1
            elif char not in "\r\n":
                output[index] = " "
        elif in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == "/" and next_char == "/":
            output[index] = output[index + 1] = " "
            line_comment = True
            index += 1
        elif char == "/" and next_char == "*":
            output[index] = output[index + 1] = " "
            block_comment = True
            index += 1
        index += 1
    if in_string or block_comment:
        raise ConfigurationError("Configuration contains an unterminated string or block comment.")
    return "".join(output)


def parse_jsonc(source: str) -> dict[str, Any]:
    uncommented = _remove_jsonc_comments(source)
    output = list(uncommented)
    in_string = False
    escaped = False
    for index, char in enumerate(uncommented):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == ",":
            next_index = index + 1
            while next_index < len(uncommented) and uncommented[next_index].isspace():
                next_index += 1
            if next_index < len(uncommented) and uncommented[next_index] in "}]":
                output[index] = " "
    try:
        value = json.loads("".join(output))
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"Configuration is not valid JSON/JSONC: {exc}") from exc
    if not isinstance(value, dict):
        raise ConfigurationError("Configuration root must be a JSON object.")
    return value


def _config_file(home: Path, client: str) -> Path:
    directory = home / ".config" / client
    candidates = (directory / f"{client}.jsonc", directory / f"{client}.json")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _server_config(client: str, uv_executable: Path, planner_directory: Path) -> dict[str, Any]:
    server = planner_directory / "server.py"
    config: dict[str, Any] = {
        "type": "local",
        "command": [
            str(uv_executable),
            "run",
            "--project",
            str(planner_directory),
            "--no-dev",
            "python",
            str(server),
        ],
    }
    if client == "kilo":
        config.update({"enabled": True, "timeout": 120000})
    else:
        config["cwd"] = "."
        config["timeout"] = {"startup": 120000}
    return config


def _backup_path(path: Path) -> Path:
    candidate = path.with_name(path.name + ".bak")
    if not candidate.exists():
        return candidate
    suffix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = path.with_name(path.name + f".bak.{suffix}")
    counter = 1
    while candidate.exists():
        candidate = path.with_name(path.name + f".bak.{suffix}.{counter}")
        counter += 1
    return candidate


def _write_config(path: Path, config: dict[str, Any]) -> Path | None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ConfigurationError(f"Refusing to replace symlinked configuration: {path}")
    backup: Path | None = None
    if path.exists():
        backup = _backup_path(path)
        shutil.copy2(path, backup)
        mode = path.stat().st_mode & 0o777
    else:
        mode = 0o600

    serialized = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as temporary_file:
            temporary_file.write(serialized)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.chmod(temporary_name, mode)
        os.replace(temporary_name, path)
    except Exception:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
        raise
    return backup


def configure_client(
    client: str,
    config_path: Path,
    uv_executable: Path,
    planner_directory: Path,
) -> tuple[bool, Path | None]:
    if client not in {"kilo", "opencode"}:
        raise ConfigurationError(f"Unsupported MCP client: {client}")
    if config_path.is_symlink():
        raise ConfigurationError(f"Refusing to update symlinked configuration: {config_path}")
    config = parse_jsonc(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    mcp_config = config.setdefault("mcp", {})
    if not isinstance(mcp_config, dict):
        raise ConfigurationError(f"The 'mcp' field in {config_path} must be an object.")
    if client == "opencode":
        mcp_config = mcp_config.setdefault("servers", {})
        if not isinstance(mcp_config, dict):
            raise ConfigurationError(f"The 'mcp.servers' field in {config_path} must be an object.")

    instructions = config.setdefault("instructions", [])
    if not isinstance(instructions, list) or any(not isinstance(item, str) for item in instructions):
        raise ConfigurationError(f"The 'instructions' field in {config_path} must be an array of paths.")
    global_instructions = str(Path(__file__).resolve().parent.parent / "GLOBAL_AGENTS.md")
    instructions_missing = global_instructions not in instructions
    if instructions_missing:
        instructions.append(global_instructions)

    expected = _server_config(client, uv_executable, planner_directory)
    current = mcp_config.get("plan-orchestrator")
    if current is not None:
        if current == expected:
            if instructions_missing:
                existed = config_path.exists()
                backup = _write_config(config_path, config)
                return True, backup if existed else None
            return False, None
        raise ConfigurationError(
            f"{config_path} already has a different 'plan-orchestrator' entry; "
            "it was left unchanged. Review it and merge the server command manually."
        )
    mcp_config["plan-orchestrator"] = expected

    existed = config_path.exists()
    backup = _write_config(config_path, config)
    return True, backup if existed else None


def configure(home: Path, clients: list[str]) -> list[dict[str, Any]]:
    root = Path(__file__).resolve().parent
    uv_path = shutil.which("uv")
    if uv_path is None:
        raise ConfigurationError(
            "uv is required to bootstrap the isolated environment when the MCP server starts."
        )
    if not (root / "pyproject.toml").is_file() or not (root / "server.py").is_file():
        raise ConfigurationError(f"Planner project is incomplete: {root}")
    results = []
    for client in clients:
        path = _config_file(home, client)
        changed, _ = configure_client(client, path, Path(uv_path), root)
        results.append({"client": client, "path": str(path), "changed": changed})
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Register the planner MCP server in global client configs.")
    parser.add_argument("--home", type=Path, default=Path.home(), help="Home directory (primarily for testing).")
    parser.add_argument(
        "--clients",
        nargs="+",
        choices=("kilo", "opencode"),
        default=["kilo", "opencode"],
        help="MCP clients to configure.",
    )
    args = parser.parse_args()
    for result in configure(args.home.expanduser().resolve(), args.clients):
        action = "registered" if result["changed"] else "already configured"
        print(f"{result['client']}: {action} ({result['path']})")


if __name__ == "__main__":
    main()
