"""Bounded in-memory export. Draw text literally, without HTML interpretation."""

import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
from threading import Lock

from app.budgets.service import inr
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .service import stamp

LOCK = Lock()
for weight in (400, 700):
    pdfmetrics.registerFont(
        TTFont(
            "SW" + str(weight),
            str(Path(__file__).parent / "fonts" / f"Print{weight}.ttf"),
        )
    )


def raw(v):
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, str) and v.lstrip(" \t\n\r\v\f\ufeff\u200b").startswith(
        ("=", "+", "-", "@", "＋", "－", "＝", "＠")
    ):
        return "'" + v
    return v


def csv_bytes(doc):
    buf = StringIO(newline="")
    writer = csv.writer(buf)

    def write(values):
        writer.writerow([raw(v) for v in values])

    if doc["title"] == "Transactions":
        block = doc["tables"][0]
        write(block["columns"])
        for line in block["rows"]:
            write(line)
    else:
        write(["Report", "From", "Through", "Generated", "Scope"])
        write([doc["title"], doc["start"], doc["end"], doc["generated"], doc["scope"]])
        if doc["cards"]:
            write(doc["cards"].keys())
            write(doc["cards"].values())
        for block in doc["tables"]:
            write([])
            write([block["title"], block["note"]])
            write(block["columns"])
            for line in block["rows"]:
                write(line)
    return buf.getvalue().encode("utf-8-sig")


INK = "#162F29"
GREEN = "#073D30"
MUTED = "#47615A"
PALE = "#EDF6F0"
WHITE = "#FFFFFF"
W, H = A4
X = 32
WIDTH = W - 2 * X


def display(v, col):
    if v is None:
        return "N/A"
    if isinstance(v, date):
        return stamp(v)
    if isinstance(v, Decimal):
        if col.endswith("INR"):
            return ("-" if v < 0 else "") + "₹" + inr(abs(v))
        return format(v, "f") + (
            "%" if col.endswith("%") else " pp" if col.endswith(" pp") else ""
        )
    return str(v)


def wrap(text, width, font, size):
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip()
        if pdfmetrics.stringWidth(candidate, font, size) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = ""
        for ch in word:
            if current and pdfmetrics.stringWidth(current + ch, font, size) > width:
                lines.append(current)
                current = ""
            current += ch
    return lines + [current]


class Print:
    def __init__(self, doc):
        self.doc = doc
        self.buf = BytesIO()
        self.pdf = Canvas(self.buf, pagesize=A4, pageCompression=1)
        self.pdf.setTitle("SpendWise | " + doc["title"])
        self.pdf.setAuthor("SpendWise")
        self.page()

    def rect(self, x, y, w, h, color):
        self.pdf.setFillColor(color)
        self.pdf.rect(x, y, w, h, fill=1, stroke=0)

    def text(self, x, y, s, size=9, color=INK, bold=False, right=False):
        self.pdf.setFillColor(color)
        self.pdf.setFont("SW700" if bold else "SW400", size)
        (self.pdf.drawRightString if right else self.pdf.drawString)(x, y, s)

    def page(self):
        d = self.doc
        if self.pdf.getPageNumber() > 0 and hasattr(self, "y"):
            self.pdf.showPage()
        self.rect(0, H - 48, W, 48, GREEN)
        self.text(X, H - 31, "SpendWise", 17, WHITE, True)
        self.text(W - X, H - 29, d["title"], 10, "#C1F699", True, True)
        self.text(X, 24, "PRIVATE   /   INR    •    " + d["generated"], 8, MUTED)
        self.text(
            W - X, 24, "Page " + str(self.pdf.getPageNumber()), 8, MUTED, True, True
        )
        self.y = H - 69

    def paragraph(self, content):
        for line in wrap(content, WIDTH, "SW400", 9):
            if self.y < 56:
                self.page()
            self.text(X, self.y, line, 9, MUTED)
            self.y -= 13
        self.y -= 5

    def header(self, title, cols, widths):
        self.text(X, self.y, title, 12, GREEN, True)
        self.y -= 8
        self.cells(cols, widths, True)

    def cells(self, values, widths, head=False, alt=False, again=None):
        size = 8 if len(values) < 9 else 7.4
        font = "SW700" if head else "SW400"
        lines = [
            wrap(str(v), w - 8, font, size) for v, w in zip(values, widths, strict=True)
        ]
        while any(lines):
            space = int((self.y - 52) / 11)
            n = max(map(len, lines))
            if not head and (space < 1 or n > space and n < 52):
                self.page()
                again()
                space = int((self.y - 52) / 11)
            n = min(n, max(1, space))
            h = 8 + n * 11
            if head or alt:
                self.rect(X, self.y - h, WIDTH, h, GREEN if head else PALE)
            x = X
            for i, (cell, w) in enumerate(zip(lines, widths, strict=True)):
                right = not head and self.numeric[i]
                for j, line in enumerate(cell[:n]):
                    self.text(
                        x + w - 4 if right else x + 4,
                        self.y - 12 - j * 11,
                        line,
                        size,
                        WHITE if head else INK,
                        head,
                        right,
                    )
                del cell[:n]
                x += w
            self.y -= h
            if any(lines) and not head:
                self.page()
                again()

    def block(self, b):
        cols = b["columns"]
        if self.y < 115:
            self.page()
        if b["title"] == "Leading spending categories" and all(
            pdfmetrics.stringWidth(row[0], "SW400", 8) <= 148 for row in b["rows"]
        ):
            if self.y < 115 + len(b["rows"]) * 17:
                self.page()
            self.text(X, self.y, b["title"], 12, GREEN, True)
            self.y -= 16
            self.paragraph(b["note"])
            maximum = max(row[1] for row in b["rows"])
            for label, amount, share in b["rows"]:
                self.text(X, self.y, label, 8)
                self.rect(
                    X + 155, self.y - 1, float(amount / maximum) * 193, 7, "#218465"
                )
                self.text(
                    W - X - 65, self.y, display(amount, "INR"), 8, INK, True, True
                )
                self.text(W - X, self.y, display(share, "%"), 8, INK, False, True)
                self.y -= 17
            self.y -= 6
            return
        if b["note"]:
            self.paragraph(b["note"])
        if b["chart"]:
            points = [r for r in b["rows"] if isinstance(r[1], Decimal) and r[1] > 0][
                :5
            ]
            if points:
                if self.y < 155 + len(points) * 15:
                    self.page()
                high = max(r[1] for r in points)
                self.text(
                    X, self.y, cols[1] + "  /  First positive values", 8, MUTED, True
                )
                self.y -= 16
                for r in points:
                    label = display(r[0], cols[0])
                    self.text(X, self.y, wrap(label, 145, "SW400", 8)[0], 8)
                    self.rect(
                        X + 150, self.y - 1, float(r[1] / high) * 245, 7, "#218465"
                    )
                    self.text(W - X, self.y, display(r[1], cols[1]), 8, INK, True, True)
                    self.y -= 15
                self.y -= 8
        # Split wide statement metadata into a paired line for each posting.
        statement = b["title"] == "Transaction statement"
        indices = [0, 1, 2, 3, 4, 6, 10] if statement else list(range(len(cols)))
        header = [cols[i] for i in indices]
        weights = (
            [0.5, 1.1, 1.45, 1, 1.4, 1.5, 1.5]
            if statement
            else [
                1.4
                if c
                in (
                    "Measure",
                    "Description",
                    "Goal",
                    "Loan",
                    "Category",
                    "Warning",
                    "Account",
                )
                else 1
                for c in header
            ]
        )
        widths = [WIDTH * w / sum(weights) for w in weights]

        def repeat():
            self.numeric = [
                c.endswith(("INR", "%"))
                or c
                in ("Selected", "Comparison", "Change INR / pp", "Remaining", "Result")
                for c in header
            ]
            self.header(b["title"], header, widths)

        if self.y < 96:
            self.page()
        repeat()
        if not b["rows"]:
            self.y -= 17
            self.text(
                X, self.y, "No matching records or estimates available.", 9, MUTED
            )
        for idx, r in enumerate(b["rows"]):
            extra = ""
            if statement:
                extra = "   /   ".join(
                    x
                    for x in [
                        r[5],
                        r[7],
                        (
                            "Principal "
                            + display(r[8], cols[8])
                            + "  Interest "
                            + display(r[9], cols[9])
                        )
                        if r[8] is not None
                        else "",
                    ]
                    if x
                )
                if self.y < 100 + 11 * len(wrap(extra, WIDTH - 8, "SW400", 8)):
                    self.page()
                    repeat()
            self.cells(
                [
                    display(
                        r[i],
                        ("Difference pp" if r[0] == "Savings rate %" else "Amount INR")
                        if cols[i] == "Change INR / pp"
                        else r[0]
                        if cols[i] in ("Selected", "Comparison", "Result")
                        else cols[i],
                    )
                    for i in indices
                ],
                widths,
                alt=idx % 2 == 0,
                again=repeat,
            )
            if extra:
                self.numeric = [False]
                self.cells([extra], [WIDTH], alt=idx % 2 == 0, again=repeat)
                self.numeric = [c.endswith("INR") for c in header]
        self.y -= 14

    def overview(self):
        blocks = {b["title"]: b["rows"] for b in self.doc["tables"]}
        comparison = blocks.get("Period comparison")
        if not comparison or not any(self.doc["cards"].values()):
            return
        money = []
        for idx, label in [(0, "Income"), (3, "Net expenses")]:
            for j, period in [(1, "selected"), (2, "prior")]:
                amount = comparison[idx][j]
                if amount is not None and amount >= 0:
                    money.append((label + " / " + period, amount))
        rates = [
            ("Savings / selected", comparison[-1][1]),
            ("Savings / prior", comparison[-1][2]),
        ]
        budgets = blocks.get("Budget performance")
        if budgets and len(budgets) == 1:
            rates.append(("Budget used", budgets[0][4]))
        rates = [(label, v) for label, v in rates if v is not None and v >= 0]
        if self.y < 160:
            self.page()
        height = 0
        for x, title, values, unit in [
            (X, "Income and spending", money, "INR"),
            (X + 272, "Savings and budget", rates, "%"),
        ]:
            if not values:
                continue
            high = max([v for _, v in values] + [100 if unit == "%" else 1])
            self.text(x, self.y, title, 10, GREEN, True)
            for i, (label, v) in enumerate(values):
                y = self.y - 16 - i * 20
                self.text(x, y, label, 8, MUTED)
                self.text(x + 255, y, display(v, unit), 8, INK, True, True)
                self.rect(x, y - 7, 255, 4, PALE)
                self.rect(
                    x,
                    y - 7,
                    255 * float(v / high),
                    4,
                    "#62817A" if "prior" in label else "#12835D",
                )
            height = max(height, len(values) * 20 + 22)
        self.y -= height

    def render(self):
        d = self.doc
        self.text(X, self.y - 12, d["title"], 21, GREEN, True)
        self.y -= 34
        self.text(
            X,
            self.y,
            stamp(d["start"]) + " - " + stamp(d["end"]) + "    /    " + d["coverage"],
            10,
            GREEN,
            True,
        )
        self.y -= 20
        self.paragraph(d["scope"])
        for i, (label, v) in enumerate(d["cards"].items()):
            if not i % 3:
                if self.y < 115:
                    self.page()
                self.y -= 46
            x = X + (i % 3) * (WIDTH + 6) / 3
            self.rect(x, self.y + 6, (WIDTH - 12) / 3, 40, PALE)
            self.text(x + 9, self.y + 32, label, 8, MUTED)
            value = display(v, label)
            self.text(
                x + 9,
                self.y + 13,
                value,
                min(13, 150 / pdfmetrics.stringWidth(value, "SW700", 1)),
                GREEN,
                True,
            )
        self.y -= 16
        self.overview()
        for b in d["tables"]:
            self.block(b)
        self.pdf.save()
        return self.buf.getvalue()


def pdf_bytes(doc):
    with LOCK:
        return Print(doc).render()
