"""Write the tutorial's sample PDFs. All names and figures are fictional.

Run from the repository root:  uv run python <path>/make_sample_pdfs.py data/pdfs
"""

import sys
from pathlib import Path

import pymupdf

CSS = """
body { font-family: sans-serif; font-size: 11pt; }
h1 { font-size: 16pt; } h2 { font-size: 13pt; }
table { border-collapse: collapse; } td, th { border: 1px solid black; padding: 3px; }
"""

POLICY = [
    """<h1>Customer Refund and Returns Policy</h1>
<p>Brightline Data Services. Effective 1 January 2025.</p>
<h2>1. Refunds</h2>
<p>Approved refunds are issued to the original payment method within 5 business days
of approval.</p>
<p>Members of the Brightline Plus program receive approved refunds within 2 business days.</p>
<p>Refunds are not available for usage fees that have already been invoiced.</p>""",
    """<h2>2. Returns</h2>
<p>Hardware may be returned within 30 days of delivery in its original packaging.</p>
<p>Opened software licences cannot be returned.</p>
<h2>3. How to ask for a refund</h2>
<p>Email billing@brightline.example with the invoice number, for example INV-2041.</p>""",
]


def msa(customer: str, year: int, notice_days: int, late_fee: str) -> list[str]:
    return [
        f"""<h1>Master Services Agreement</h1>
<p>Between Brightline Data Services ("Supplier") and {customer} ("Customer").</p>
<h2>1. Term</h2>
<p>This agreement starts on 1 March {year} and runs for an initial term of 24 months.
It renews automatically for further 12-month periods.</p>
<h2>2. Services</h2>
<p>Supplier provides the analytics platform, support and training described in section 4.</p>""",
        f"""<h2>4. Fees and payment</h2>
<p>4.1 Invoices are payable within 30 days of the invoice date (net 30).</p>
<p>4.2 Late fees: overdue amounts accrue interest at {late_fee} per month.</p>
<table>
<tr><th>Service</th><th>Monthly fee</th></tr>
<tr><td>Platform</td><td>$4,000</td></tr>
<tr><td>Support</td><td>$1,200</td></tr>
<tr><td>Training</td><td>$150 per hour</td></tr>
</table>""",
        f"""<h2>9. Termination</h2>
<p>9.1 Either party may terminate this agreement for convenience with {notice_days} days'
written notice.</p>
<p>9.2 Either party may terminate at once if the other party materially breaches this
agreement and does not cure the breach within 15 days.</p>""",
    ]


INVOICE = [
    """<h1>Invoice INV-2041</h1>
<p>Brightline Data Services. Billed to: Acme Corp. Issued 1 June 2025. Due 1 July 2025.</p>
<table>
<tr><th>Item</th><th>Amount</th></tr>
<tr><td>Platform fee, June 2025</td><td>$4,000</td></tr>
<tr><td>Support, June 2025</td><td>$1,200</td></tr>
<tr><td>Total due</td><td>$5,200</td></tr>
</table>""",
]


def write_pdf(path: Path, pages: list[str]) -> None:
    pdf = pymupdf.open()
    for html in pages:
        page = pdf.new_page()
        page.insert_htmlbox(pymupdf.Rect(50, 50, 545, 790), html, css=CSS)
    pdf.set_metadata({"title": path.stem, "creator": "make_sample_pdfs.py"})
    pdf.save(path, deflate=True)


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    write_pdf(out / "policy.pdf", POLICY)
    write_pdf(out / "msa-acme-2025.pdf", msa("Acme Corp", 2025, 60, "1.5%"))
    write_pdf(out / "msa-globex-2024.pdf", msa("Globex Ltd", 2024, 30, "1.0%"))
    write_pdf(out / "invoice-inv-2041.pdf", INVOICE)


if __name__ == "__main__":
    main()
