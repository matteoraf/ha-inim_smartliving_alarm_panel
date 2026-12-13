"""quality_scale.yaml: every rule of the scale, and what it says agrees with
the code (hassfest does not check the file for custom integrations)."""

import ast
from importlib import import_module
import json
from pathlib import Path
import tomllib
from typing import Any

from homeassistant.util.yaml import load_yaml_dict
import pytest

from custom_components.inim_smartliving_alarm.const import PLATFORMS

ROOT = Path(__file__).parent.parent
COMPONENT = ROOT / "custom_components" / "inim_smartliving_alarm"

# The rules of the scale, by tier, as Home Assistant 2026.10 lists them
# (script/hassfest/quality_scale.py). Updated when a newer version adds rules.
RULES = {
    "bronze": [
        "action-setup",
        "appropriate-polling",
        "brands",
        "common-modules",
        "config-flow",
        "config-flow-test-coverage",
        "dependency-transparency",
        "docs-actions",
        "docs-conditions",
        "docs-high-level-description",
        "docs-installation-instructions",
        "docs-removal-instructions",
        "docs-triggers",
        "entity-event-setup",
        "entity-unique-id",
        "has-entity-name",
        "runtime-data",
        "test-before-configure",
        "test-before-setup",
        "unique-config-entry",
    ],
    "silver": [
        "action-exceptions",
        "config-entry-unloading",
        "docs-configuration-parameters",
        "docs-installation-parameters",
        "entity-unavailable",
        "integration-owner",
        "log-when-unavailable",
        "parallel-updates",
        "reauthentication-flow",
        "test-coverage",
    ],
    "gold": [
        "devices",
        "diagnostics",
        "discovery",
        "discovery-update-info",
        "docs-data-update",
        "docs-examples",
        "docs-known-limitations",
        "docs-supported-devices",
        "docs-supported-functions",
        "docs-troubleshooting",
        "docs-use-cases",
        "dynamic-devices",
        "entity-category",
        "entity-device-class",
        "entity-disabled-by-default",
        "entity-translations",
        "exception-translations",
        "icon-translations",
        "reconfiguration-flow",
        "repair-issues",
        "stale-devices",
    ],
    "platinum": ["async-dependency", "inject-websession", "strict-typing"],
}

# Home Assistant core's strict mypy settings
STRICT_SETTINGS = (
    "check_untyped_defs",
    "disallow_incomplete_defs",
    "disallow_subclassing_any",
    "disallow_untyped_calls",
    "disallow_untyped_decorators",
    "disallow_untyped_defs",
    "warn_return_any",
    "warn_unreachable",
)


def rules() -> dict[str, Any]:
    """The rules as the file lists them."""
    return load_yaml_dict(str(COMPONENT / "quality_scale.yaml"))["rules"]


def status(name: str) -> str:
    """A rule's status."""
    value = rules()[name]
    return value if isinstance(value, str) else value["status"]


def test_every_rule_listed_once() -> None:
    expected = [rule for tier in RULES.values() for rule in tier]
    assert len(expected) == 54
    assert sorted(rules()) == sorted(expected)


@pytest.mark.parametrize("name", sorted(rule for t in RULES.values() for rule in t))
def test_status_and_comment(name: str) -> None:
    """done, or a status with a comment; todo and exempt always explained."""
    value = rules()[name]
    if isinstance(value, str):
        assert value == "done"
        return
    assert set(value) <= {"status", "comment"}
    assert value["status"] in {"done", "todo", "exempt"}
    if value["status"] != "done":
        assert value.get("comment", "").strip()


def test_manifest_declares_no_tier() -> None:
    """Home Assistant sets a tier only for its own integrations."""
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    assert "quality_scale" not in manifest


def test_parallel_updates_in_every_platform() -> None:
    assert status("parallel-updates") == "done"
    for platform in PLATFORMS:
        module = import_module(f"custom_components.inim_smartliving_alarm.{platform}")
        assert module.PARALLEL_UPDATES == 0, platform


def test_strict_typing_configured() -> None:
    assert status("strict-typing") == "done"
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    mypy = pyproject["tool"]["mypy"]
    assert mypy["files"] == ["custom_components/inim_smartliving_alarm"]
    for setting in STRICT_SETTINGS:
        assert mypy[setting] is True, setting


def test_coordinator_failures_translated() -> None:
    """The coordinator's failures have their texts in every language."""
    assert status("exception-translations") == "done"
    tree = ast.parse((COMPONENT / "coordinator.py").read_text(encoding="utf-8"))
    used = {
        value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.keyword) and node.arg == "translation_key"
        for value in ast.walk(node.value)
        if isinstance(value, ast.Constant) and isinstance(value.value, str)
    }
    assert used >= {
        "update_cannot_connect",
        "update_cannot_connect_in_use",
        "update_failed",
        "update_error",
        "board_auth_failed",
    }
    for path in ("strings.json", "translations/en.json", "translations/it.json"):
        texts = json.loads((COMPONENT / path).read_text(encoding="utf-8"))
        assert used <= set(texts["exceptions"]), path
