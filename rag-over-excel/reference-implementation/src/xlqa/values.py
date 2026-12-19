"""Turn stored cell values into what Excel shows, and into numbers with an explicit unit and scale."""

import re
from datetime import date, datetime

from xlqa.formulas import ErrorValue, Scalar
from xlqa.schemas import Unit

TEXT_NUMBER = re.compile(r"^\s*(\()?\s*(-)?\s*\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(%)?\s*(\))?\s*$")
US_DATE = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*$")
ISO_DATE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})\s*$")
THOUSANDS_NOTE = re.compile(r"(?i)\bin thousands\b|\(\s*\$\s*000\s*\)|\$000")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_number(x: float) -> str:
    """Thousands separators; whole numbers without decimals, others to 2 decimals."""
    if abs(x - round(x)) < 1e-9:
        return f"{round(x):,}"
    return f"{x:,.2f}"


def _decimals(section: str) -> int:
    m = re.search(r"\.(0+)", section)
    return len(m.group(1)) if m else 0


def _display_number(x: float, section: str) -> str:
    d = _decimals(section)
    if "%" in section:
        return f"{x * 100:.{d}f}%"
    if '"x"' in section:
        return f"{x:.{d}f}x"
    body = f"{x:,.{d}f}" if "," in section else f"{x:.{d}f}"
    if "$" in section:
        body = "$" + body
    if section.startswith("(") and section.endswith(")"):
        body = f"({body})"
    return body


def display(value: Scalar | date, number_format: str = "General") -> str:
    """The text Excel would show for this value and number format (the subset our files use)."""
    if value is None:
        return ""
    if isinstance(value, ErrorValue):
        return value.code
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, str):
        return value
    if isinstance(value, datetime | date):
        d = value.date() if isinstance(value, datetime) else value
        fmt = number_format.lower()
        if fmt == "mm/dd/yyyy":
            return f"{d.month:02d}/{d.day:02d}/{d.year}"
        if fmt == "mmm-yy":
            return f"{MONTHS[d.month - 1]}-{d.year % 100:02d}"
        return d.isoformat()
    x = float(value)
    if number_format == "General":
        return format_number(x).replace(",", "") if abs(x - round(x)) < 1e-9 else f"{x:.10g}"
    sections = number_format.split(";")
    if x < 0 and len(sections) > 1:
        return _display_number(-x, sections[1])
    if x < 0:
        return "-" + _display_number(-x, sections[0])
    return _display_number(x, sections[0])


def parse_text_number(text: str) -> float | None:
    """'42,500' -> 42500.0, '(1,230)' -> -1230.0, '6.5%' -> 0.065. Anything else -> None."""
    m = TEXT_NUMBER.match(text)
    if m is None:
        return None
    open_paren, minus, whole, frac, pct, close_paren = m.groups()
    if bool(open_paren) != bool(close_paren):
        return None
    x = float(whole.replace(",", "") + (frac or ""))
    if open_paren or minus:
        x = -x
    if pct:
        x /= 100
    return x


def parse_text_date(text: str) -> date | None:
    """'6/30/2029' (US order) or '2029-06-30' -> date. Anything else -> None."""
    m = US_DATE.match(text)
    try:
        if m:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        m = ISO_DATE.match(text)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return None


def infer_unit(number_format: str, header: str, thousands_note: bool) -> tuple[Unit, int]:
    """Unit and scale for a numeric cell. First rule that applies wins."""
    fmt = number_format
    h = header.lower()
    if '"x"' in fmt:
        return "ratio", 1
    if "%" in fmt:
        return "percent", 1
    if "(bps)" in h:
        return "bps", 1
    if THOUSANDS_NOTE.search(header):
        return "USD", 1000
    if thousands_note and ("#,##0" in fmt or "$" in fmt):
        return "USD", 1000
    if "$" in fmt:
        return "USD", 1
    return "number", 1


def unit_note(unit: Unit | None, scale: int, number: float | None) -> str:
    """A short, explicit statement of what the number means, for evidence text."""
    if number is None or unit is None:
        return ""
    if unit == "USD" and scale == 1000:
        return f" ($000; = {format_number(number * 1000)} USD)"
    if unit == "USD":
        return " (USD)"
    if unit == "percent":
        return f" (percent; = {format_number(number * 10000)} bps)"
    if unit == "bps":
        return " (bps)"
    if unit == "ratio":
        return " (ratio)"
    return ""
