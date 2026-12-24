"""Reads the first sheet of an .xlsx (or a .csv) into rows keyed by normalised header. Standard library only."""
import csv
import io
import re
import zipfile
from xml.etree import ElementTree

# canonical column => accepted header spellings (compared lower-cased, without punctuation or bracketed text)
ALIASES = {
    "reg_no": ["regno", "registerno", "registernumber", "registrationno", "registrationnumber", "regnumber", "rollno", "rollnumber"],
    "faculty_id": ["facultyid", "facid", "empid", "employeeid", "staffid", "id"],
    "name": ["name", "studentname", "facultyname", "fullname"],
    "year": ["year", "yearofstudy", "yr"],
    "dept": ["dept", "department", "branch"],
    "section": ["section", "sec"],
    "email": ["email", "emailid", "gmail", "gmailid", "mail", "mailid", "emailaddress"],
    "phone": ["phone", "phoneno", "phonenumber", "mobile", "mobileno", "mobilenumber", "contact", "contactno"],
    "courses": ["courses", "course", "coursecode", "coursecodes", "coursehandled", "coursesmapped", "listofcoursesmapped", "coursemapped", "coursesenrolled"],
    "faculties": ["faculties", "faculty", "facultyids", "facultiesmapped", "listoffacultiesmapped", "facultymapped", "facultyidmapped"],
}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_XML_BYTES = 30 * 1024 * 1024  # a zipped sheet can expand enormously


def read(content: bytes, extension: str) -> list[dict[str, str]]:
    grid = _xlsx(content) if extension == "xlsx" else _csv(content)
    grid = [row for row in grid if any(str(c).strip() for c in row)]
    if len(grid) < 2:
        return []
    headers = [_canonical(h) for h in grid[0]]
    rows = []
    for line in grid[1:]:
        row: dict[str, str] = {}
        for i, key in enumerate(headers):
            if key and key not in row:
                row[key] = str(line[i]).strip() if i < len(line) else ""
        rows.append(row)
    return rows


def _canonical(header: str) -> str | None:
    # "Courses (codes)" and "Course Handled (code)" are the same columns as "Courses" / "Course Handled"
    name = re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", str(header)).lower())
    return next((key for key, names in ALIASES.items() if name in names), None)


def _csv(content: bytes) -> list[list[str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")  # Excel's plain "CSV" on Windows
    first = text.split("\n", 1)[0]
    delimiter = ";" if first.count(";") > first.count(",") else "\t" if first.count("\t") > first.count(",") else ","
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))


def _part(book: zipfile.ZipFile, name: str):
    if book.getinfo(name).file_size > MAX_XML_BYTES:
        raise ValueError("The workbook is too large.")
    return ElementTree.fromstring(book.read(name))


def _xlsx(content: bytes) -> list[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            names = book.namelist()
            shared = []
            if "xl/sharedStrings.xml" in names:
                for item in _part(book, "xl/sharedStrings.xml").findall(f"{NS}si"):
                    plain = item.find(f"{NS}t")
                    shared.append(plain.text or "" if plain is not None else
                                  "".join(run.findtext(f"{NS}t", "") for run in item.findall(f"{NS}r")))
            sheet = "xl/worksheets/sheet1.xml"
            if sheet not in names:
                sheet = next((n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n)), None)
            if sheet is None:
                raise ValueError("The workbook has no worksheet.")
            root = _part(book, sheet)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError):
        raise ValueError("Not a valid .xlsx file.")

    grid = []
    for row in root.iterfind(f"{NS}sheetData/{NS}row"):
        cells: dict[int, str] = {}
        for cell in row.findall(f"{NS}c"):
            kind = cell.get("t", "")
            value = cell.findtext(f"{NS}v", "")
            if kind == "s":
                value = shared[int(value)] if value.isdigit() and int(value) < len(shared) else ""
            elif kind == "inlineStr":
                value = cell.findtext(f"{NS}is/{NS}t", "")
            elif kind in ("", "n"):
                value = _number(value)
            cells[_column(cell.get("r", "A"))] = value
        if cells:
            grid.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return grid


def _column(ref: str) -> int:
    letters = re.match(r"[A-Z]*", ref.upper()).group() or "A"
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return min(n, 200) - 1


def _number(value: str) -> str:
    """Excel stores 9876543210 as a number; avoid "9.87654321E9" in the output."""
    if "e" in value.lower():
        try:
            return f"{float(value):.0f}"
        except (ValueError, OverflowError):
            return value
    return value.split(".")[0] if re.fullmatch(r"-?\d+\.0+", value) else value
