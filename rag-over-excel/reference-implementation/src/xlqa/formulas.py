"""A small, read-only evaluator for the formula subset our workbooks use.

Cached values win. When a formula has no cached value, it is evaluated here. Anything outside the
supported subset raises UnsupportedFormula: it is never guessed, and never treated as zero.
"""

import math
import re
from dataclasses import dataclass
from datetime import datetime

from openpyxl.utils import column_index_from_string, get_column_letter
from pydantic import BaseModel, ConfigDict

from xlqa.schemas import ValueOrigin
from xlqa.workbook import WorkbookData

ERROR_CODES = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
SUPPORTED_FUNCTIONS = ("SUM", "SUMIF", "COUNTIF", "IF", "MIN", "MAX", "AVERAGE")


class ErrorValue(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str


class UnsupportedFormula(Exception):
    """The formula uses syntax or a function outside the supported subset."""


Scalar = float | str | bool | datetime | ErrorValue | None


@dataclass(frozen=True)
class RangeValue:
    values: list[Scalar]


Operand = Scalar | RangeValue


@dataclass(frozen=True)
class Resolved:
    value: Scalar
    origin: ValueOrigin


TOKEN = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<string>"(?:[^"]|"")*")
  | (?P<error>\#(?:REF!|DIV/0!|VALUE!|NAME\?|N/A|NUM!|NULL!))
  | (?P<func>[A-Z][A-Z0-9.]*)(?=\()
  | (?P<ref>(?:(?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!)?\$?[A-Z]{1,3}\$?[0-9]+(?::\$?[A-Z]{1,3}\$?[0-9]+)?)
  | (?P<number>[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)
  | (?P<bool>TRUE|FALSE)\b
  | (?P<op><>|<=|>=|[-+*/=<>&(),])
    """,
    re.VERBOSE,
)


def tokenize(formula: str) -> list[tuple[str, str]]:
    text = formula[1:] if formula.startswith("=") else formula
    pos = 0
    out: list[tuple[str, str]] = []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if m is None:
            raise UnsupportedFormula(f"cannot parse {formula!r} at position {pos + 1}")
        kind = m.lastgroup or ""
        if kind != "ws":
            out.append((kind, m.group(kind)))
        pos = m.end()
    return out


def _num(v: Scalar) -> float | ErrorValue:
    if isinstance(v, ErrorValue):
        return v
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, int | float):
        return float(v)
    return ErrorValue(code="#VALUE!")


def _matches(cell: Scalar, criteria: Scalar) -> bool:
    if isinstance(criteria, str):
        if criteria[:1] in "<>=" and criteria:
            raise UnsupportedFormula(f"criteria with operators are not supported: {criteria!r}")
        return isinstance(cell, str) and cell.casefold() == criteria.casefold()
    if isinstance(criteria, int | float) and not isinstance(criteria, bool):
        return isinstance(cell, int | float) and not isinstance(cell, bool) and float(cell) == float(criteria)
    return cell == criteria


class Evaluator:
    def __init__(self, workbook: WorkbookData) -> None:
        self._wb = workbook
        self._memo: dict[tuple[str, str], Resolved] = {}
        self._active: set[tuple[str, str]] = set()

    def resolve(self, sheet: str, cell: str) -> Resolved:
        key = (sheet, cell)
        if key in self._memo:
            return self._memo[key]
        data = self._wb.sheet(sheet)
        raw = data.cells.get(cell) if data is not None else None
        if raw is None:
            result = Resolved(None, "empty")
        elif raw.formula is None:
            v = raw.value
            result = Resolved(float(v) if isinstance(v, int) and not isinstance(v, bool) else v, "stored")
        elif raw.cached is not None:
            c = raw.cached
            if isinstance(c, str) and c in ERROR_CODES:
                result = Resolved(ErrorValue(code=c), "error")
            else:
                result = Resolved(float(c) if isinstance(c, int) and not isinstance(c, bool) else c, "cached")
        else:
            if key in self._active:
                raise UnsupportedFormula(f"circular reference at {sheet}!{cell}")
            self._active.add(key)
            try:
                value = _Parser(self, sheet, raw.formula).parse()
            finally:
                self._active.discard(key)
            if isinstance(value, RangeValue):
                value = ErrorValue(code="#VALUE!")
            result = Resolved(value, "error" if isinstance(value, ErrorValue) else "evaluated")
        self._memo[key] = result
        return result

    def value(self, sheet: str, cell: str) -> Scalar:
        return self.resolve(sheet, cell).value

    def sheet_exists(self, sheet: str) -> bool:
        return self._wb.sheet(sheet) is not None


class _Parser:
    def __init__(self, ev: Evaluator, sheet: str, formula: str) -> None:
        self.ev = ev
        self.sheet = sheet
        self.formula = formula
        self.tokens = tokenize(formula)
        self.i = 0

    def parse(self) -> Operand:
        value = self.comparison()
        if self.i != len(self.tokens):
            raise UnsupportedFormula(f"unexpected {self.tokens[self.i][1]!r} in {self.formula!r}")
        return value

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, text: str) -> None:
        tok = self.peek()
        if tok is None or tok[1] != text:
            raise UnsupportedFormula(f"expected {text!r} in {self.formula!r}")
        self.i += 1

    def comparison(self) -> Operand:
        left = self.additive()
        tok = self.peek()
        if tok is not None and tok[0] == "op" and tok[1] in ("=", "<>", "<", ">", "<=", ">="):
            self.i += 1
            right = self.additive()
            return _compare(tok[1], _scalar(left), _scalar(right))
        return left

    def additive(self) -> Operand:
        left = self.term()
        while (tok := self.peek()) is not None and tok[1] in ("+", "-", "&"):
            self.i += 1
            right = self.term()
            left = _arith(tok[1], _scalar(left), _scalar(right))
        return left

    def term(self) -> Operand:
        left = self.unary()
        while (tok := self.peek()) is not None and tok[1] in ("*", "/"):
            self.i += 1
            right = self.unary()
            left = _arith(tok[1], _scalar(left), _scalar(right))
        return left

    def unary(self) -> Operand:
        tok = self.peek()
        if tok is not None and tok[1] in ("-", "+"):
            self.i += 1
            value = _num(_scalar(self.unary()))
            if isinstance(value, ErrorValue):
                return value
            return -value if tok[1] == "-" else value
        return self.primary()

    def primary(self) -> Operand:
        tok = self.peek()
        if tok is None:
            raise UnsupportedFormula(f"unexpected end of {self.formula!r}")
        kind, text = tok
        self.i += 1
        if kind == "number":
            return float(text)
        if kind == "string":
            return text[1:-1].replace('""', '"')
        if kind == "bool":
            return text == "TRUE"
        if kind == "error":
            return ErrorValue(code=text)
        if kind == "ref":
            return self.reference(text)
        if kind == "func":
            return self.function(text)
        if text == "(":
            value = self.comparison()
            self.take(")")
            return value
        raise UnsupportedFormula(f"unexpected {text!r} in {self.formula!r}")

    def reference(self, text: str) -> Operand:
        sheet = self.sheet
        if "!" in text:
            sheet_part, text = text.rsplit("!", 1)
            sheet = sheet_part[1:-1].replace("''", "'") if sheet_part.startswith("'") else sheet_part
        if not self.ev.sheet_exists(sheet):
            return ErrorValue(code="#REF!")
        text = text.replace("$", "")
        if ":" not in text:
            return self.ev.value(sheet, text)
        start, end = text.split(":")
        c1, r1 = _split(start)
        c2, r2 = _split(end)
        values: list[Scalar] = []
        for r in range(min(r1, r2), max(r1, r2) + 1):
            for c in range(min(c1, c2), max(c1, c2) + 1):
                values.append(self.ev.value(sheet, f"{get_column_letter(c)}{r}"))
        return RangeValue(values)

    def arguments(self) -> list[Operand]:
        self.take("(")
        args: list[Operand] = []
        tok = self.peek()
        if tok is not None and tok[1] == ")":
            self.i += 1
            return args
        while True:
            args.append(self.comparison())
            tok = self.peek()
            if tok is not None and tok[1] == ",":
                self.i += 1
                continue
            self.take(")")
            return args

    def function(self, name: str) -> Operand:
        if name not in SUPPORTED_FUNCTIONS:
            raise UnsupportedFormula(f"function {name} is not supported")
        args = self.arguments()
        if name == "IF":
            if len(args) not in (2, 3):
                raise UnsupportedFormula("IF takes 2 or 3 arguments")
            cond = _scalar(args[0])
            if isinstance(cond, ErrorValue):
                return cond
            chosen = args[1] if bool(_num(cond)) else (args[2] if len(args) == 3 else False)
            return _scalar(chosen)
        if name in ("SUMIF", "COUNTIF"):
            expected = (2, 3) if name == "SUMIF" else (2,)
            if len(args) not in expected or not isinstance(args[0], RangeValue):
                raise UnsupportedFormula(f"{name} needs a range and a criteria")
            criteria = _scalar(args[1])
            cells = args[0].values
            if name == "COUNTIF":
                return float(sum(1 for c in cells if _matches(c, criteria)))
            sum_cells = args[2].values if len(args) == 3 and isinstance(args[2], RangeValue) else cells
            total = 0.0
            for c, s in zip(cells, sum_cells, strict=True):
                if _matches(c, criteria):
                    if isinstance(s, ErrorValue):
                        return s
                    if isinstance(s, int | float) and not isinstance(s, bool):
                        total += float(s)
            return total
        numbers: list[float] = []
        for arg in args:
            if isinstance(arg, RangeValue):
                for v in arg.values:
                    if isinstance(v, ErrorValue):
                        return v
                    if isinstance(v, int | float) and not isinstance(v, bool):
                        numbers.append(float(v))
            else:
                n = _num(arg)
                if isinstance(n, ErrorValue):
                    return n
                numbers.append(n)
        if name == "SUM":
            return math.fsum(numbers)
        if not numbers:
            return ErrorValue(code="#DIV/0!") if name == "AVERAGE" else 0.0
        if name == "MIN":
            return min(numbers)
        if name == "MAX":
            return max(numbers)
        return math.fsum(numbers) / len(numbers)


def _split(ref: str) -> tuple[int, int]:
    m = re.match(r"^([A-Z]{1,3})([0-9]+)$", ref)
    if m is None:
        raise UnsupportedFormula(f"bad reference {ref!r}")
    letters: str = str(m.group(1))
    return int(column_index_from_string(letters)), int(str(m.group(2)))


def _scalar(v: Operand) -> Scalar:
    if isinstance(v, RangeValue):
        return ErrorValue(code="#VALUE!")
    return v


def _arith(op: str, a: Scalar, b: Scalar) -> Scalar:
    if op == "&":
        if isinstance(a, ErrorValue):
            return a
        if isinstance(b, ErrorValue):
            return b
        return f"{'' if a is None else a}{'' if b is None else b}"
    x, y = _num(a), _num(b)
    if isinstance(x, ErrorValue):
        return x
    if isinstance(y, ErrorValue):
        return y
    if op == "+":
        return x + y
    if op == "-":
        return x - y
    if op == "*":
        return x * y
    if y == 0:
        return ErrorValue(code="#DIV/0!")
    return x / y


def _ordered(op: str, x: float | str, y: float | str) -> bool:
    if isinstance(x, str) and isinstance(y, str):
        pairs = {"<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}
    elif isinstance(x, float) and isinstance(y, float):
        pairs = {"<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}
    else:
        return False
    return pairs[op]


def _compare(op: str, a: Scalar, b: Scalar) -> Scalar:
    if isinstance(a, ErrorValue):
        return a
    if isinstance(b, ErrorValue):
        return b
    if isinstance(a, str) and isinstance(b, str):
        x: float | str = a.casefold()
        y: float | str = b.casefold()
    elif isinstance(a, str) or isinstance(b, str):
        return op == "<>"
    else:
        nx, ny = _num(a), _num(b)
        if isinstance(nx, ErrorValue) or isinstance(ny, ErrorValue):
            return ErrorValue(code="#VALUE!")
        x, y = nx, ny
    if op == "=":
        return x == y
    if op == "<>":
        return x != y
    return _ordered(op, x, y)
