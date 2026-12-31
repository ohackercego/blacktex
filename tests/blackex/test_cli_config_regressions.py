from __future__ import annotations

from pathlib import Path
import os
import subprocess
import sys
from types import SimpleNamespace

from blackex_cli.cli_init_mixin import _gateway_launch
from blackex_cli.config_migrations import plan_migrations
from blackex_cli.gateway_session_store import _creation_policy
from blackex_cli._launchers import _launcher_script, mint_launcher, runtime_command
from scripts.build.launchers import render_wrapper, write_launchers


def test_cli_sends_configured_custom_model_and_provider_without_model_flag():
    model = "zai-org/glm-5.3-flash"
    cli = SimpleNamespace(
        model=model,
        provider="custom",
        _explicit_model_override=False,
        _typed_provider=None,
        _resumed=False,
        _default_alias_route=None,
    )

    launch = _gateway_launch(cli)
    request = _creation_policy(launch)

    assert request["model"] == model
    assert request["provider"] == "custom"


def test_legacy_runner_uses_configured_custom_route(monkeypatch, tmp_path):
    import run_agent

    home = tmp_path / "home"
    home.mkdir()
    (home / "config.yaml").write_text(
        "model:\n  provider: custom\n  default: org/model\n  base_url: http://127.0.0.1:8000/v1\n  api_key: test-key\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BLACKEX_HOME", str(home))
    captured = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def run_conversation(self, _query):
            return {"completed": True, "api_calls": 1, "messages": [], "final_response": "OK"}

    monkeypatch.setattr(run_agent, "AIAgent", FakeAgent)
    run_agent.main(query="hello")

    assert captured["model"] == "org/model"
    assert captured["provider"] == "custom"
    assert captured["base_url"] == "http://127.0.0.1:8000/v1"
    assert captured["api_key"] == "test-key"


def test_minted_wrapper_marks_relaunch_before_cli_entry():
    wrapper = render_wrapper("blackex_cli.main:main", "src", "venv/lib/site-packages")
    marker = "sys._blackex_relaunched = True"
    assert marker in wrapper
    assert wrapper.index(marker) < wrapper.index("importlib.import_module(BLACKTEX_ENTRY_MODULE)")
    checkout_launcher = _launcher_script("blackex", Path(__file__).parents[2], None)
    assert checkout_launcher.index(marker) < checkout_launcher.index("runpy.run_module('run_agent'")
    assert checkout_launcher.index(marker) < checkout_launcher.index("if not sys.argv[1:]")
    assert "runpy.run_path(" in checkout_launcher
    assert "cli.py'" in checkout_launcher
    assert "if not sys.argv[1:]" in checkout_launcher

    gateway_dispatch = "if sys.argv[1:2] == ['gateway']"
    assert checkout_launcher.index(marker) < checkout_launcher.index(gateway_dispatch)
    assert "runpy.run_module('blackex_cli.main'" in checkout_launcher

    # One-shot queries retain the legacy runner and its established model resolution.
    assert checkout_launcher.index(gateway_dispatch) < checkout_launcher.index(
        "runpy.run_module('run_agent'"
    )
    assert checkout_launcher.index("if not sys.argv[1:]") < checkout_launcher.index(
        "runpy.run_module('run_agent'"
    )
    assert checkout_launcher.index("_single_subcommand_target(sys.argv[1:])") < checkout_launcher.index(
        "runpy.run_module('run_agent'"
    )
    official_launcher = _launcher_script("blacktex", Path(__file__).parents[2], None)
    for launcher in (official_launcher, checkout_launcher):
        assert marker in launcher
        assert "runpy.run_path(" in launcher
        assert "runpy.run_module('blackex_cli.main'" in launcher
        assert "runpy.run_module('run_agent'" in launcher


def test_launcher_dispatch_recognizes_resume_shortcuts():
    from blackex_cli.main import _single_subcommand_target

    assert _single_subcommand_target(["--resume", "latest"]) == "chat"
    assert _single_subcommand_target(["--continue"]) == "chat"
    assert _single_subcommand_target(["-c", "work session"]) == "chat"
    assert _single_subcommand_target(["setup"]) == "setup"
    assert _single_subcommand_target(["doctor"]) == "doctor"
    assert _single_subcommand_target(["hello", "world"]) is None


def test_launcher_publication_includes_official_and_compatibility_names():
    from blackex_cli._launchers import ENTRY_POINTS, WINDOWS_BIN_LAUNCHERS

    assert "blacktex" in ENTRY_POINTS
    assert "blackex" in ENTRY_POINTS
    assert "blacktex" in WINDOWS_BIN_LAUNCHERS
    assert "blackex" in WINDOWS_BIN_LAUNCHERS


def test_generated_posix_launcher_has_clean_lf_shebang(tmp_path):
    commands = write_launchers(
        tmp_path,
        {"blackex": "blackex_cli.main:main"},
        python="venv/bin/python",
        repo="src",
        site="venv/lib/python/site-packages",
        target="linux-x86_64",
    )

    launcher = (tmp_path / commands["blackex"]).read_bytes()
    assert launcher.startswith(b"#!/usr/bin/env bash\n")
    assert b"\r" not in launcher

    runner = Path(__file__).parents[2] / "scripts/run-in-blackex-env"
    runner_bytes = runner.read_bytes()
    assert runner_bytes.startswith(b"#!/usr/bin/env bash\n")
    assert b"\r" not in runner_bytes


def test_minted_closure_launcher_keeps_lf_and_accepts_both_query_forms(tmp_path):
    root = Path(__file__).parents[2]
    command_dir = tmp_path / ".blackex" / "bin"
    command_dir.mkdir(parents=True)
    launcher = mint_launcher("blackex", root, command_dir, Path(sys.executable), None)

    assert launcher is not None
    contents = launcher.read_bytes()
    assert contents.startswith(b"#!/bin/sh\n")
    assert b"\r" not in contents
    assert " -I " not in contents.decode()

    home = tmp_path / "home"
    env = {**os.environ, "BLACKEX_HOME": str(home), "PYTHONPATH": str(tmp_path / "invalid")}
    positional = subprocess.run([str(launcher), "hello", "--list-tools"], env=env, capture_output=True,
                                text=True, timeout=30, check=False)
    query_flag = subprocess.run([str(launcher), "--query", "hello", "--list-tools"], env=env,
                                capture_output=True, text=True, timeout=30, check=False)
    for done in (positional, query_flag):
        assert done.returncode == 0, done.stderr
        assert "not a `blackex` command" not in done.stderr
        assert "Available Tools" in done.stdout or "Available tools" in done.stdout


def test_minted_launcher_routes_setup_and_doctor_to_canonical_cli(tmp_path):
    root = Path(__file__).parents[2]
    command_dir = tmp_path / ".blacktex" / "bin"
    command_dir.mkdir(parents=True)
    launcher = mint_launcher("blacktex", root, command_dir, Path(sys.executable), None)

    home = tmp_path / "clean-home"
    env = {**os.environ, "BLACKEX_HOME": str(home), "PYTHONPATH": str(tmp_path / "invalid")}
    setup = subprocess.run([str(launcher), "setup"], env=env, input="", capture_output=True,
                           text=True, timeout=60, check=False)
    assert "User Query: setup" not in setup.stdout
    assert "setup" in setup.stdout.lower()

    doctor = subprocess.run([str(launcher), "doctor"], env=env, capture_output=True,
                            text=True, timeout=60, check=False)
    assert "User Query: doctor" not in doctor.stdout
    assert "doctor" in doctor.stdout.lower()


def test_runtime_command_preserves_model_config_with_ambient_python_overrides_isolated(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "config.yaml").write_text(
        "model:\n  provider: custom\n  default: zai-org/glm-5.3-flash\n", encoding="utf-8")
    command = runtime_command(Path(__file__).parents[2], code=(
        "import json; from blackex_cli.runtime_provider import _get_model_config; "
        "print(json.dumps(_get_model_config()))"), python=sys.executable, home=home)
    assert "-I" not in command
    assert command[1] == "-c"
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "invalid")}
    done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    assert '"provider": "custom"' in done.stdout
    assert '"default": "zai-org/glm-5.3-flash"' in done.stdout


def test_oneshot_exit_summary_uses_human_fallbacks(monkeypatch, capsys, tmp_path):
    from datetime import datetime, timedelta
    from blackex_cli.cli_session_mixin import CLISessionMixin

    monkeypatch.setenv("BLACKEX_HOME", str(tmp_path / "home"))
    cli = SimpleNamespace(
        conversation_history=[{"role": "user", "content": "hello"}],
        session_start=datetime.now() - timedelta(seconds=2),
        session_id="test-session",
        _session_db=None,
        _unsaved_reply=None,
    )
    CLISessionMixin._print_exit_summary(cli, clear_screen=False)
    output = capsys.readouterr().out
    for key in ("cli.session.exit_resume_hint", "cli.session.exit_label_session",
                "cli.session.exit_label_duration", "cli.session.exit_label_messages"):
        assert key not in output
    assert "Resume this session" in output
    assert "Session: test-session" in output
    assert "Duration:" in output
    assert "Messages: 1" in output


def test_legacy_blacktex_attachment_storage_migrates_to_blackex_home():
    plan = plan_migrations(
        {"attachments": {"storage": "blacktex-home"}},
        current_ver=61,
        check_mcp=False,
    )

    assert plan.document["attachments"]["storage"] == "blackex-home"
    assert not plan.warnings


def test_attachment_storage_workspace_is_preserved_by_migration():
    plan = plan_migrations(
        {"attachments": {"storage": "workspace"}},
        current_ver=61,
        check_mcp=False,
    )

    assert plan.document["attachments"]["storage"] == "workspace"


def test_unversioned_legacy_attachment_storage_migrates_without_warning():
    plan = plan_migrations(
        {"attachments": {"storage": "blacktex-home"}},
        current_ver=0,
        unversioned=True,
        check_mcp=False,
    )

    assert plan.document["attachments"]["storage"] == "blackex-home"
    assert not plan.warnings


def test_fresh_cli_toolsets_keep_core_on_and_optional_off():
    from tools.toolsets import _DEFAULT_OFF_TOOLSETS, _get_platform_tools, resolve_toolset

    enabled = _get_platform_tools({}, "cli", include_default_mcp_servers=False)
    principal = {"terminal", "web", "code_execution", "vision", "browser", "memory", "todo"}
    optional = {"a2a", "browser_cdp", "discord", "image_gen", "video_gen", "x_search"}

    assert principal <= enabled
    assert optional.isdisjoint(enabled)
    assert "browser_exec" in resolve_toolset("browser")
    assert optional <= _DEFAULT_OFF_TOOLSETS


def test_content_filter_copy_identifies_model_safety_and_suggests_alternatives():
    from agent.turn_failure_copy import content_policy_copy

    message = content_policy_copy(label="Provider", summary="Request blocked by safety")

    assert "model's safety filter" in message
    assert "free-tier models can be especially strict" in message
    assert "openai/gpt-4.1-mini" in message
    assert "anthropic/claude-sonnet-4" in message
