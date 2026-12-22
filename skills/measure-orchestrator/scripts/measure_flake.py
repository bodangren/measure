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
# A name is whole when no word character, and no `.`, `::`, `/`, or `[` that leads to one, extends it.
BEFORE = r"(?<![\w-])(?<![\w-]\.)(?<![\w\]-]::)(?<![\w-]/)"
AFTER = r"(?![\w\[-])(?!(?:\.|::|/)[\w-])"


def whole(name: str) -> str:
    return BEFORE + re.escape(name) + AFTER


def names_test(output: str, name: str) -> bool:
    """True when the output holds the name as a whole name."""
    pattern = whole(name)
    if re.search(r"\s", name):
        # A name with spaces can be a part of a longer name. It must follow a mark or two
        # spaces and end its line (a duration may follow).
        pattern = (r"(?m)(?:^|[^\w\s-]|[ \t]{2})[ \t]*" + re.escape(name)
                   + r"(?=[ \t]*(?:\(?\d+(?:\.\d+)?[ \t]?m?s\)?)?[ \t]*\r?$)")
    return re.search(pattern, ANSI_RE.sub("", output)) is not None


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


def record_flake(repo: Path, track: str, head: str, label: str, name: str, command: str) -> list[str]:
    """Append the row of a counted flake. Return the lines to print."""
    path = repo / "measure" / "tech-debt.md"
    try:
        data = path.read_bytes()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        data, text = b"", ""
    lines = text.splitlines()
    columns = columns_of(lines)
    values = {
        "date": datetime.date.today().isoformat(),
        "track": track,
        "item": f"`{name}` flaky in {label}",
        "severity": "Low",
        "status": "Open",
        "notes": f"The full run failed at {head[:8]}. `{command}` exited 0 two times. Then the unchanged {label} command exited 0.",
    }
    row = "| " + " | ".join(re.sub(r"(?<!\\)\|", r"\\|", " ".join(values[c.lower()].split())) for c in columns or COLUMNS) + " |"
    said: list[str] = []
    if columns:
        status = [column.lower() for column in columns].index("status")
        for line in lines:
            if line.startswith("|") and re.search(whole(name), line):
                found = cells(line)
                if len(found) != len(columns) or found[status].lower() != "resolved":
                    said.append(f"{label}: measure/tech-debt.md already has an open row for {name}: it needs its own fix card")
                    break
    if columns is None:
        why = "the file is missing or its form is not understood"
    elif len(lines) + 1 > TECH_DEBT_CAP:
        why = f"the file is at its {TECH_DEBT_CAP}-line cap"
    else:
        end = b"\r\n" if b"\r\n" in data else b"\n"
        with path.open("ab") as registry:
            registry.write((b"" if data.endswith(b"\n") else end) + row.encode("utf-8") + end)
        return [*said, f"{label}: added one row to measure/tech-debt.md; commit it"]
    return [*said, f"{label}: measure/tech-debt.md not written ({why}); add this row by hand:", f"  {row}"]
