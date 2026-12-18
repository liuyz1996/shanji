"""Repeatable checks for the shipped Windows application. No network or user profile."""

import argparse
import ast
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

import lizard


ROOT = Path(__file__).resolve().parents[1]
NON_COMMENT_LIMIT = 100
COMPLEXITY_LIMIT = 20
REFERENCE_SHA = "13be8aff80f4bd58b518e566f07201e1996fc83067f1aa2cf246ffa9bc3f4d13"
PROTOTYPE_SHA = "b08119f17c003d4ff699662cbd64a85b003e9c2af650b9ab2f35c4612cfe9fe5"


def run_check(label, args):
    result = subprocess.run(args, cwd=ROOT, check=False)
    print(f"{label} exit={result.returncode}", flush=True)
    return result.returncode == 0


def check_sources():
    python = [ROOT / "main.py", *sorted((ROOT / "shanji").rglob("*.py"))]
    scripts = sorted((ROOT / "ui").glob("*.js"))
    for path in python:
        ast.parse(path.read_text("utf-8"), filename=path.name)
    print(
        f"Python AST files={len(python)}, desktop JS files={len(scripts)}", flush=True
    )
    syntax = [run_check(path.name, ["node", "--check", str(path)]) for path in scripts]
    failures = []
    metrics = []
    for path in python + scripts:
        for function in lizard.analyze_file(str(path)).function_list:
            lines = function.nloc
            complexity = function.cyclomatic_complexity
            metrics.append((lines, complexity))
            if lines > NON_COMMENT_LIMIT or complexity > COMPLEXITY_LIMIT:
                failures.append(
                    f"{path.name}:{function.start_line} {function.name} NLOC={lines} CCN={complexity}"
                )
    for failure in failures:
        print(failure)
    print(
        f"Lizard functions={len(metrics)} max_nloc={max(x for x, _ in metrics)} "
        f"max_ccn={max(y for _, y in metrics)} violations={len(failures)}",
        flush=True,
    )
    return all(syntax) and not failures


def check_baselines():
    for relative, expected in (
        ("ui/reference.html", REFERENCE_SHA),
        ("prototype/standalone.html", PROTOTYPE_SHA),
    ):
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != expected:
            print(f"Unexpected reference change: {relative}")
            return False
    print("Frozen HTML checksums OK", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--eslint",
        type=Path,
        default=ROOT / ".qa-tools/node_modules/eslint/bin/eslint.js",
    )
    args = parser.parse_args()
    ruff = shutil.which("ruff") or str(Path(sys.executable).with_name("ruff.exe"))
    checks = [
        check_baselines(),
        check_sources(),
        run_check(
            "Ruff",
            [
                ruff,
                "check",
                "--no-cache",
                "--select",
                "E4,E7,E9,F,B",
                "main.py",
                "shanji",
            ],
        ),
        run_check(
            "Pylint",
            [
                sys.executable,
                "-m",
                "pylint",
                "--errors-only",
                "--persistent=no",
                "--extension-pkg-allow-list=PySide6",
                "--generated-members=connect",
                "main.py",
                "shanji",
            ],
        ),
        run_check(
            "ESLint",
            [
                "node",
                str(args.eslint.resolve()),
                "--config",
                "tools/eslint.config.mjs",
                "ui/*.js",
            ],
        ),
    ]
    if (ROOT / ".git").exists():
        checks.append(
            run_check(
                "Whitespace",
                ["git", "-c", "core.safecrlf=false", "diff", "--check", "HEAD"],
            )
        )
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
