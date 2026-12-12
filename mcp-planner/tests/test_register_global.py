from __future__ import annotations

import json
from pathlib import Path

import pytest

from register_global import ConfigurationError, configure_client, parse_jsonc


def test_jsonc_parser_handles_comments_urls_and_trailing_commas() -> None:
    parsed = parse_jsonc(
        '{\n  // retain this setting\n  "endpoint": "https://example.test/a//b",\n'
        '  "items": [1, 2,],\n}\n'
    )
    assert parsed == {"endpoint": "https://example.test/a//b", "items": [1, 2]}


@pytest.mark.parametrize("client", ["kilo", "opencode"])
def test_registration_preserves_existing_values_and_creates_backup(
    tmp_path: Path, client: str
) -> None:
    config_path = tmp_path / f"{client}.jsonc"
    original = '{\n  // existing user setting\n  "theme": "dark",\n}\n'
    config_path.write_text(original, encoding="utf-8")
    uv = tmp_path / "uv"
    planner_directory = tmp_path / "mcp-planner"

    changed, _ = configure_client(client, config_path, uv, planner_directory)
    saved = json.loads(config_path.read_text(encoding="utf-8"))
    key_path = ["mcp", "servers", "plan-orchestrator"] if client == "opencode" else [
        "mcp",
        "plan-orchestrator",
    ]
    entry = saved
    for key in key_path:
        entry = entry[key]

    assert changed is True
    assert saved["theme"] == "dark"
    assert entry["command"] == [
        str(uv),
        "run",
        "--project",
        str(planner_directory),
        "--no-dev",
        "python",
        str(planner_directory / "server.py"),
    ]
    assert str(Path(__file__).parents[2] / "GLOBAL_AGENTS.md") in saved["instructions"]
    assert config_path.with_name(config_path.name + ".bak").read_text(encoding="utf-8") == original
    assert configure_client(client, config_path, uv, planner_directory) == (False, None)


def test_registration_refuses_to_replace_conflicting_server(tmp_path: Path) -> None:
    config_path = tmp_path / "kilo.json"
    original = json.dumps({"mcp": {"plan-orchestrator": {"command": ["custom"]}}})
    config_path.write_text(original, encoding="utf-8")

    with pytest.raises(ConfigurationError, match="different"):
        configure_client("kilo", config_path, tmp_path / "uv", tmp_path / "mcp-planner")
    assert config_path.read_text(encoding="utf-8") == original
