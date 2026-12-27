"""The package must fail with an actionable error when a core dependency is missing."""

from __future__ import annotations

import subprocess
import sys


def _run(code):
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)


def test_healthy_import():
    out = _run("import glyphpress; print('ok', glyphpress.__version__)")
    assert "ok 0.1.1" in out.stdout


def test_missing_pillow_is_actionable():
    code = (
        "import sys\n"
        "class Blocker:\n"
        "    def find_module(self, name, path=None):\n"
        "        if name == 'PIL' or name.startswith('PIL.'):\n"
        "            return self\n"
        "    def load_module(self, name):\n"
        "        raise ModuleNotFoundError(f\"No module named '{name}'\", name=name)\n"
        "sys.meta_path.insert(0, Blocker())\n"
        "try:\n"
        "    import glyphpress\n"
        "    print('NO ERROR')\n"
        "except ModuleNotFoundError as exc:\n"
        "    print('MESSAGE:', str(exc))\n"
    )
    out = _run(code)
    assert "NO ERROR" not in out.stdout
    assert "Pillow" in out.stdout and "pkg install" in out.stdout


def test_missing_other_core_dependencies_are_actionable():
    blocker = (
        "class Blocker:\n"
        "    def find_module(self, name, path=None):\n"
        "        if name == PACKAGE or name.startswith(PACKAGE + '.'):\n"
        "            return self\n"
        "    def load_module(self, name):\n"
        "        raise ModuleNotFoundError(f\"No module named '{name}'\", name=name)\n"
        "sys.meta_path.insert(0, Blocker())\n"
    )
    for package in ("reportlab", "pypdf", "fontTools"):
        code = (
            "import sys\n"
            + blocker.replace("PACKAGE", repr(package))
            + "try:\n"
            + "    import glyphpress\n"
            + "    print('NO ERROR')\n"
            + "except ModuleNotFoundError as exc:\n"
            + "    print('MESSAGE:', str(exc))\n"
        )
        out = _run(code)
        assert "NO ERROR" not in out.stdout
        assert "Install it with" in out.stdout
