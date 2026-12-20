"""Checks that need no Home Assistant: the integration's files fit together.

What runs inside Home Assistant is checked by hassfest in the workflow.
"""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "custom_components" / "ovos"
MODULES = sorted(PKG.rglob("*.py"))


def test_every_module_parses():
    for path in MODULES:
        ast.parse(path.read_text(), filename=str(path))


def test_relative_imports_resolve():
    """A module the integration imports from itself must exist -- catches a
    leftover import of a file that was taken out."""
    for path in MODULES:
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.ImportFrom) or not node.level:
                continue
            base = path.parent
            for _ in range(node.level - 1):
                base = base.parent
            target = base.joinpath(*node.module.split(".")) if node.module else base
            names = [] if node.module else [a.name for a in node.names]
            candidates = [target] if node.module else [base / n for n in names]
            for c in candidates:
                assert c.with_suffix(".py").exists() or (c / "__init__.py").exists(), \
                    f"{path.relative_to(ROOT)}: no module {c.relative_to(ROOT)}"


def test_every_device_platform_has_its_file():
    src = (PKG / "device" / "__init__.py").read_text()
    platforms = ast.literal_eval(re.search(r"DEVICE_PLATFORMS = (\[.*?\])", src, re.S).group(1))
    for platform in platforms:
        assert (PKG / f"{platform}.py").exists(), platform
        assert (PKG / "device" / f"{platform}.py").exists(), platform


def test_translations_match_strings():
    strings = json.loads((PKG / "strings.json").read_text())
    assert json.loads((PKG / "translations" / "en.json").read_text()) == strings


def test_config_flow_steps_have_texts():
    steps = json.loads((PKG / "strings.json").read_text())["config"]["step"]
    src = (PKG / "config_flow.py").read_text()
    for step in re.findall(r'step_id="(\w+)"', src):
        assert step in steps, step


def test_manifest():
    manifest = json.loads((PKG / "manifest.json").read_text())
    assert manifest["domain"] == "ovos"
    assert re.fullmatch(r"\d+\.\d+\.\d+((a|b|rc)\d+)?", manifest["version"])
    assert "emkay-voice/ha-ovos-integration" in manifest["documentation"]


def test_the_state_is_matched_under_the_old_names():
    """handle_message gives _update_from the old name of a message sent under
    its ovos.* name (ovos_bus_names.legacy), so a case for an ovos.* name
    would never match."""
    from ovos_bus_names import NAMES
    tree = ast.parse((PKG / "device" / "bus.py").read_text())
    update = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_update_from")
    cases = {c.value for n in ast.walk(update) if isinstance(n, ast.MatchValue)
             for c in [n.value] if isinstance(c, ast.Constant)}
    assert cases & set(NAMES)
    assert not cases & set(NAMES.values())


def test_ovos_bus_names_is_a_requirement():
    manifest = json.loads((PKG / "manifest.json").read_text())
    assert any(r.startswith("ovos-bus-names") for r in manifest["requirements"])
