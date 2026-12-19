# Sample data for the RAG-over-Excel requirements

**Everything here is fictional.** The borrowers, loans, people and figures are invented test fixtures.

These workbooks are the reference data for [`../rag-over-excel-requirements.md`](../rag-over-excel-requirements.md): its answer key (section 5.3), its tests and its acceptance criteria. Each workbook contains problems a RAG system over Excel must handle. The requirements explain them in section 7 (H-1 to H-16).

| File | Contents |
| --- | --- |
| `loan_tape_2026Q3_FINAL.xlsx` | Fund loan tape at 9/30/2026: title block, totals row, a hidden notes column (with a planted prompt injection in L13), a two-table Summary sheet, a Definitions sheet and a hidden stale sheet |
| `loan_tape_2026Q3_draft.xlsx` | Conflicting draft of the Q3 tape (Northwind funded 82,000; Ironclad rated 4) |
| `loan_tape_2026Q2.xlsx` | Q2 tape: spread in % rather than bps, a number and the maturity dates stored as text |
| `borrower_financials_ironclad_fabrication.xlsx` | Wide quarterly P&L, merged headers, fiscal year ending June 30, $ in thousands, a `#REF!` cell, a footnote |
| `borrower_financials_northwind_cold_chain.xlsx` | Long quarterly table in whole dollars, calendar year |
| `covenant_compliance_tracker.xlsx` | Covenant results for Q2 and Q3 2026, with formula-driven status and cell notes (waiver, cure) that override it |
| `answer_key.json` | The answer key in machine-readable form: for Q-1 to Q-15, the question, expected status and values, the cells an answer must cite, the notes, conflicts and errors it must report, and a reference plan of tool calls. The tutorial's tests and evaluation read it. |

## Regenerating

```bash
uv run --no-project --with openpyxl==3.1.5 python generate_sample_data.py
```

The script overwrites the workbooks and prints the derived figures (LTM EBITDA, leverage, totals, weighted average spread, cushions) that the answer key uses.

**Formulas have no cached values.** openpyxl writes formulas without computing them, so a reader that only looks at cached values (for example `openpyxl.load_workbook(..., data_only=True)`) sees `None` in every formula cell. This is intentional: it is problem H-4. Opening and saving a file in Excel or LibreOffice adds cached values. Don't do that to the copies used by the tests.
