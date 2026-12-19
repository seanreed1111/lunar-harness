"""The deliberately naive baseline: every cell value in one prompt. It exists to be beaten."""

import json

from xlqa.model_client import ChatModel
from xlqa.workbook import default_data_dir, list_workbook_files, load_workbook_file


async def naive_answer(question: str, model: ChatModel) -> str:
    cells: list[dict[str, str]] = []
    for path in list_workbook_files(default_data_dir()):
        wb = load_workbook_file(path)
        for sheet in wb.sheets:
            for cell in sheet.cells.values():
                shown = cell.formula if cell.formula is not None else cell.value
                cells.append({"cell": cell.ref.label, "value": str(shown)})
    content = f"Cells: {json.dumps(cells)}\nQuestion: {question}\nReply as JSON: {{\"answer\": \"...\"}}"
    result = await model.complete_json([{"role": "user", "content": content}])
    return str(result.data.get("answer", ""))
