"""The text rules of the flake rule of measure_prereq.py.

`names_test` finds the named test in the output of a failed gate. `record_flake`
adds one row to measure/tech-debt.md. It only appends: it never deletes, rewrites,
or reorders a line.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path

TECH_DEBT_CAP = 50
COLUMNS = ["Date", "Track", "Item", "Severity", "Status", "Notes"]
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
# For the registry only: a name is whole when no word character, and no `.`, `::`, `/`, or `[` that leads to one, extends it.
BEFORE = r"(?<![\w-])(?<![\w-]\.)(?<![\w\]-]::)(?<![\w-]/)"
AFTER = r"(?![\w\[-])(?!(?:\.|::|/)[\w-])"
# The marks that the runners print before the name of a failed test.
MARK = r"(?:FAILED|FAIL:?|ERROR:?|--- FAIL:|not ok \d+ -|\u2716|\u2717|\u2718|\u2715|\u00d7|\u25cf)[ \t]+"
TIME = r"\(\d+(?:\.\d+)?[ \t]?m?s\)"


def whole(name: str) -> str:
    return BEFORE + re.escape(name) + AFTER


def names_test(output: str, name: str) -> bool:
    """True when a failure line of the output holds the name, and nothing that can be part of a longer name.

    A test name can hold any character, so a line counts only in a known runner form.
    """
    node_id = "::" in name  # a pytest or cargo node id
    text = re.escape(name)
    ends = [TIME]
    if node_id:
        ends += [r"-[ \t].*", r"(?:FAILED|ERROR)(?:[ \t]+\[[ \t]*\d+%\])?"]
    end = rf"(?:[ \t]+(?:{'|'.join(ends)}))?"
    forms = [
        MARK + text + end,
        rf"(?:FAIL|ERROR): {text} \((?:[A-Za-z_]\w*\.)+[A-Za-z_]\w*\)",  # unittest
        rf"test {text} \.\.\. FAILED",  # cargo
    ]
    if node_id:
        forms.append(text + end)
    line_re = re.compile("|".join(forms))
    return any(line_re.fullmatch(line.strip()) for line in ANSI_RE.sub("", output).splitlines())


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def columns_of(lines: list[str]) -> list[str] | None:
    """The column names, when the file ends with the one registry table; else None."""
    start = next((i for i, line in enumerate(lines) if line.startswith("|")), None)
    if start is None or len(lines) < start + 2 or not all(line.startswith("|") for line in lines[start:]):
        return None
    columns = cells(lines[start])
    low = {column.lower() for column in columns}
    if not {"item", "status"} <= low <= {column.lower() for column in COLUMNS} or not re.fullmatch(r"\|[\s:|-]+", lines[start + 1].rstrip()):
        return None
    return columns


def registry_lines(repo: Path) -> tuple[bytes, list[str]]:
    try:
        data = (repo / "measure" / "tech-debt.md").read_bytes()
        return data, data.decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return b"", []


def flake_row(repo: Path, track: str, head: str, label: str, name: str, command: str) -> str:
    """The row of a flake, in the columns of the registry."""
    values = {
        "date": datetime.date.today().isoformat(),
        "track": track,
        "item": f"`{name}` flaky in {label}",
        "severity": "Low",
        "status": "Open",
        "notes": f"The full run failed at {head[:8]}. `{command}` exited 0 two times. Then the unchanged {label} command exited 0.",
    }
    columns = columns_of(registry_lines(repo)[1]) or COLUMNS
    return "| " + " | ".join(re.sub(r"(?<!\\)\|", r"\\|", " ".join(values[c.lower()].split())) for c in columns) + " |"


def record_flake(repo: Path, label: str, name: str, row: str) -> list[str]:
    """Append the row of a counted flake. Return the lines to print."""
    path = repo / "measure" / "tech-debt.md"
    data, lines = registry_lines(repo)
    columns = columns_of(lines)
    said: list[str] = []
    if columns:
        status = [column.lower() for column in columns].index("status")
        item = [column.lower() for column in columns].index("item")
        for line in lines:
            if not line.startswith("|"):
                continue
            found = cells(line)
            # Only the Item cell names the test: another cell can quote a name without a row for it.
            if len(found) == len(columns) and re.search(whole(name), found[item]):
                if found[status].lower() != "resolved":
                    said.append(f"{label}: measure/tech-debt.md already has an open row for {name}: it needs its own fix card")
                    break
    if columns is None:
        why = "the file is missing or its form is not understood"
    elif len(lines) + 1 > TECH_DEBT_CAP:
        why = f"the file is at its {TECH_DEBT_CAP}-line cap"
    else:
        end = b"\r\n" if b"\r\n" in data else b"\n"
        try:
            with path.open("ab") as registry:
                registry.write((b"" if data.endswith(b"\n") else end) + row.encode("utf-8") + end)
            return [*said, f"{label}: added one row to measure/tech-debt.md; commit it"]
        except OSError as exc:
            why = f"it cannot be opened for append: {exc.strerror}"
    return [*said, f"{label}: measure/tech-debt.md not written ({why}); add this row by hand:", f"  {row}"]
