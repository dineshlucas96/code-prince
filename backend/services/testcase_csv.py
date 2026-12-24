"""
Parses and validates the test-case CSV format (header row required, UTF-8, RFC 4180 quoting):

    input,expected_output,is_sample
    "3
    1 2 3","6",1

input is sent to stdin; expected_output is what the program must print; is_sample (optional, 1/true/yes)
marks cases shown to students and used by "Run". Excel and Google Sheets export this layout natively.
"""
import csv
import io

from .progress import csv_text

MAX_ROWS = 2000
MAX_CELL_BYTES = 65535
HEADERS = ["input", "expected_output", "is_sample"]
csv.field_size_limit(20 * 1024 * 1024)


def _normalise(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n").rstrip(" \t\n\0\x0b")


def parse(content: bytes) -> tuple[list[dict], list[str]]:
    """Returns (rows, errors)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], ["The file is not UTF-8. In Excel choose \"Save as CSV UTF-8\"."]
    reader = csv.reader(io.StringIO(text, newline=""))
    rows: list[dict] = []
    errors: list[str] = []
    try:
        header = next(reader, None)
        if header is None:
            return [], ["The file is empty."]
        header = [h.strip().lower() for h in header]
        if "input" not in header or "expected_output" not in header:
            return [], ['Header row must contain the columns "input" and "expected_output" (optional: "is_sample").']
        columns = {name: header.index(name) for name in HEADERS if name in header}

        for line, cells in enumerate(reader, start=2):
            if not any(c.strip() for c in cells):
                continue

            def cell(name):
                i = columns.get(name)
                return cells[i] if i is not None and i < len(cells) else ""

            stdin, output = _normalise(cell("input")), _normalise(cell("expected_output"))
            sample = cell("is_sample").strip().lower()
            if stdin == "" and output == "":
                continue
            if output == "":
                errors.append(f"Row {line}: expected_output is empty.")
            elif max(len(stdin.encode()), len(output.encode())) > MAX_CELL_BYTES:
                errors.append(f"Row {line}: a cell exceeds {MAX_CELL_BYTES} bytes.")
            elif sample not in ("", "0", "1", "true", "false", "yes", "no", "y", "n"):
                errors.append(f'Row {line}: is_sample must be 1/0, true/false or yes/no (got "{sample}").')
            else:
                rows.append({"testcase": stdin, "expected_output": output,
                             "is_trivial": sample in ("1", "true", "yes", "y")})
                if len(rows) > MAX_ROWS:
                    errors.append(f"Too many rows (max {MAX_ROWS}).")
                    break
    except csv.Error as exc:
        errors.append(f"Could not read the CSV: {exc}")

    if not rows and not errors:
        errors.append("No test cases found in the file.")
    return rows, errors


def template() -> str:
    return csv_text(HEADERS, [["3\n1 2 3", "6", 1], ["2\n5 5", "10", 1], ["4\n10 20 30 40", "100", 0]], guard=False)


def export(testcases) -> str:
    # no formula guard: the file must re-import byte for byte (negative numbers start with "-")
    return csv_text(HEADERS, ([t.testcase, t.expected_output, int(t.is_trivial)] for t in testcases), guard=False)
