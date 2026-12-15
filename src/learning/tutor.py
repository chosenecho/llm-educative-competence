"""M2 teaching path. The default replay never starts Node or contacts a model."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from decimal import Decimal, DecimalException, localcontext
from functools import lru_cache
from pathlib import Path


_ROOT = Path(__file__).resolve().parents[2]
_MODES = {"direct_analysis", "worked_example", "guided_hints", "audit_ai"}


def _version(title: str, blocks: list[dict]) -> str:
    canonical = json.dumps([title, blocks], ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:16]


def _row_text(columns: list[str], cells: list[str]) -> str:
    return "；".join(f"{col}：{cell}" for col, cell in zip(columns, cells))


def validate_material(material: dict) -> None:
    """Check import consistency including the rendered row and its source citation."""
    error = "资料内容、版本或引用位置不一致，请检查导出的档案。"
    if not isinstance(material, dict) or set(material) != {"title", "blocks", "version"}:
        raise ValueError(error)
    title, blocks = material["title"], material["blocks"]
    if (not isinstance(title, str) or not 0 < len(title.strip()) <= 150
            or not isinstance(blocks, list) or not 0 < len(blocks) <= 200):
        raise ValueError(error)
    paragraph = table = row_number = 0
    header = None
    for block in blocks:
        if not isinstance(block, dict) or not isinstance(block.get("text"), str) or not block["text"].strip():
            raise ValueError(error)
        if block.get("kind") == "paragraph":
            paragraph += 1
            if set(block) != {"id", "text", "kind"} or block["id"] != f"P{paragraph}":
                raise ValueError(error)
            header = None
        elif block.get("kind") == "table_row":
            if set(block) != {"id", "text", "kind", "columns", "cells"}:
                raise ValueError(error)
            columns, cells = block["columns"], block["cells"]
            if (not isinstance(columns, list) or not isinstance(cells, list)
                    or not 0 < len(columns) == len(cells) <= 16
                    or not all(isinstance(c, str) and c.strip() for c in columns)
                    or len(set(columns)) != len(columns) or not all(isinstance(c, str) for c in cells)
                    or block["text"] != _row_text(columns, cells)):
                raise ValueError(error)
            if block["id"] == f"T{table + 1}.R1":
                table += 1
                header, row_number = columns, 0
            row_number += 1
            if columns != header or block["id"] != f"T{table}.R{row_number}":
                raise ValueError(error)
        else:
            raise ValueError(error)
    if sum(len(b["text"]) for b in blocks) > 50000 or material["version"] != _version(title, blocks):
        raise ValueError(error)


def parse_material(title: str, text: str) -> dict:
    """Parse one paragraph per line and small pipe/TSV tables with a header."""
    if not isinstance(title, str) or not isinstance(text, str) or not text.strip():
        raise ValueError("请粘贴一段文字或带表头的小表格。")
    title = title.strip() or "自带资料"
    if len(text) > 20000 or len(title) > 150:
        raise ValueError("请将标题控制在 150 字内，资料控制在 20,000 字内。")
    blocks = []
    lines = text.strip("\r\n").splitlines()
    paragraph = table = i = 0

    def row(line, sep):
        if sep == "|":
            line = line.strip().removeprefix("|").removesuffix("|")
        return [cell.strip() for cell in line.split(sep)]

    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip():
            continue
        sep = "\t" if "\t" in line else "|"
        if sep in line and i < len(lines) and sep in lines[i] and len(row(line, sep)) > 1:
            columns = row(line, sep)
            if not all(columns) or len(set(columns)) != len(columns) or len(columns) > 16:
                raise ValueError("小表格的列名需填写完整且不重复，最多 16 列。")
            if sep == "|" and all(re.fullmatch(r":?-{2,}:?", c) for c in row(lines[i], sep)):
                i += 1
            table += 1
            number = 0
            while i < len(lines) and sep in lines[i] and lines[i].strip():
                cells = row(lines[i], sep)
                if len(cells) != len(columns):
                    raise ValueError(f"第 {i + 1} 行与表头列数不一致。")
                i += 1
                number += 1
                blocks.append({
                    "kind": "table_row", "id": f"T{table}.R{number}",
                    "columns": columns, "cells": cells,
                    "text": _row_text(columns, cells),
                })
            if not number:
                raise ValueError("表格至少需要一行数据。")
        else:
            paragraph += 1
            blocks.append({"kind": "paragraph", "id": f"P{paragraph}", "text": line.strip()})
    if len(blocks) > 200:
        raise ValueError("请将资料控制在 200 段或表格行以内。")
    if sum(len(b["text"]) for b in blocks) > 50000:
        raise ValueError("表格内容过长，请精简列名或减少行数。")
    return {"title": title, "version": _version(title, blocks), "blocks": blocks}


@lru_cache(maxsize=1)
def _sample_text() -> str:
    bank = json.loads((_ROOT / "data/learning_v1/tasks_v1.json").read_text(encoding="utf8"))
    stimulus = next(t["stimulus"] for t in bank["tasks"] if t["task_id"] == "L1-A-PRE")
    lines = [p["text"] for p in stimulus["paragraphs"]]
    lines.append("分组\t人数\t通过\t通过率\t备考史")
    for row in stimulus["tables"][0]["rows"]:
        cells = row["cells"]
        lines.append("\t".join([
            cells["分组"].split("（")[0], str(cells["样本人数"]), str(cells["通过人数"]),
            cells["通过率"], cells["既往有备考史占比"],
        ]))
    return "\n".join(lines)


def sample_material() -> dict:
    return parse_material("考前冲刺课通过率简报", _sample_text())


def calculate(expression: str) -> str:
    """Only finite decimal literals and four operations. Never evaluate source code."""
    error = "请使用数字、括号和加减乘除，百分数可写成 90%。"
    if not isinstance(expression, str) or len(expression) > 160:
        raise ValueError(error)
    source = expression.strip().translate(str.maketrans("×÷−（）％", "*/-()%"))
    if not re.fullmatch(r"[0-9.()+*/%\t -]+", source):
        raise ValueError(error)
    source = re.sub(r"(\d+(?:\.\d*)?|\.\d+)\s*%", r"(\1/100)", source)
    if "%" in source:
        raise ValueError(error)

    def arithmetic(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(ast.get_source_segment(source, node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = arithmetic(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = arithmetic(node.left), arithmetic(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if not right:
                    raise ValueError("除数不能为零，请检查分母。")
                return left / right
        raise ValueError(error)

    try:
        with localcontext() as context:
            context.prec = 28
            number = arithmetic(ast.parse(source, mode="eval").body)
            return format(number.normalize(), "f") if number else "0"
    except (SyntaxError, DecimalException, RecursionError) as exc:
        raise ValueError(error) from exc


def _replay(session: dict, message: str) -> dict:
    material, mode = session["material"], session["mode"]
    blocks = material["blocks"]
    sample = material == sample_material()
    hints = sum(
        e.get("mode") == "guided_hints" and e["kind"] == "message" and e["contributor"] == "ai"
        for e in session["events"]
    )
    if sample:
        refs = ["T1.R1", "T1.R2", "P1", "P2"]
        if mode == "direct_analysis":
            text = ("暂时不建议全员报名。参课组通过率高出 30 个百分点，但两组起点可能不同。"
                    "参课需要主动报名并完成自测，有备考史的比例也更高（72% 对 28%）。"
                    "先比较相同备考经历、相近入学成绩的人，再判断课程的作用。")
        elif mode == "worked_example":
            text = ("① 先核对分母。参课组 180 ÷ 200 = 90%，未参课组 180 ÷ 300 = 60%。\n"
                    "② 相减得到 30 个百分点。这是观察到的组间差距。\n"
                    "③ 两组的备考史比例相差 44 个百分点，自主报名也会筛选学员。"
                    "即使课程完全无效，这些起点差异也可能影响通过率。\n"
                    "④ 我会先按入学成绩和备考史分层，比较每层的通过率，再考虑是否推广。")
        elif mode == "guided_hints":
            prompts = [
                ("先只看表格。两组通过人数相同，为什么通过率不同？", refs[:2]),
                ("回到报名规则。参课组多做了哪些事？这些事可能筛选出怎样的学员？", ["P1"]),
                ("比较表格最后一列。如果两组的备考经历相同，你预计差距会怎样变化？", refs[:2]),
                ("现在试着补完这句话：“现有材料支持……，要确认课程的作用还需要……”", ["P2"]),
            ]
            text, refs = prompts[min(hints, len(prompts) - 1)]
            if not hints and session.get("selected_refs"):
                refs = session["selected_refs"]
                if "P1" in refs:
                    text = prompts[1][0]
                elif "P2" in refs:
                    text = "这段话提到了一个没有公布的数据。它能帮助你判断两组的起点是否相同吗？"
                else:
                    text = "用你选中的表格行核对一下，通过率的分子、分母分别是哪两个数字？"
        else:
            text = ("待审建议：“通过率高了 30 个百分点，应该让所有新人报名。”\n"
                    "可以采纳前半句的算术比较。后半句还缺少依据，特别是两组备考史不同，入学成绩也未披露。"
                    "如果你来审核，会要求补充哪组数据？")
    else:
        chosen = [b for b in blocks if b["id"] in session.get("selected_refs", [])]
        if not chosen:
            chosen = [b for b in blocks if re.search(rf"(?<![A-Za-z0-9]){re.escape(b['id'])}(?![A-Za-z0-9])", message)]
        rows = [b for b in blocks if b["kind"] == "table_row"]
        selection = (chosen or rows or blocks)[:2]
        refs = [b["id"] for b in selection]
        quote = "；".join(f"「{b['text'][:100]}」" for b in selection)
        prefix = f"材料摘录：{quote}\n"
        if mode == "guided_hints":
            questions = ["你想用这段材料支持哪个具体判断？", "哪个前提一旦改变，会改变你的判断？",
                         "你准备找什么新证据来检验这个前提？"]
            text = prefix + questions[min(hints, 2)]
        elif mode == "worked_example":
            text = prefix + ("示范：先逐项核对记录的对象、时间与单位，再检查各组是否可比。"
                             "如果只有组间差异，没有排除起点差异，结论就应限于观察到的现象。")
        elif mode == "audit_ai":
            text = prefix + "审核时，把 AI 建议拆成数据、推断和行动三部分。逐项找出处，标出缺证据的推断，再决定是否采纳。"
        else:
            text = prefix + "回放只摘录原文，无法替你验证自带材料的结论。建议先核对比较对象与统计口径，再检查是否还有其他解释。"
    return {"text": text, "refs": refs, "source": "replay"}


def reply(session: dict, message: str, *, live: bool = False) -> dict:
    """Single turn. The caller owns persistence, message IDs and explicit retries."""
    if session.get("mode") not in _MODES:
        raise ValueError("未知协作方式。")
    if not isinstance(message, str) or not message.strip() or len(message) > 4000:
        raise ValueError("请发送 1–4,000 字的问题。")
    validate_material(session["material"])
    if not set(session.get("selected_refs", [])) <= {b["id"] for b in session["material"]["blocks"]}:
        raise ValueError("选中的引用位置已失效。")
    if not live:
        return _replay(session, message)
    # Whitelist current teaching context. Never forward assessments, answer keys or archive data.
    payload = {
        "goal": session["goal"], "minutes": session["minutes"], "mode": session["mode"],
        "title": session["material"]["title"],
        "selected_refs": session.get("selected_refs", []),
        "blocks": [{"id": b["id"], "text": b["text"]} for b in session["material"]["blocks"]],
        "history": [
            {"contributor": e["contributor"], "text": e["text"][:4000]}
            for e in session["events"] if e["kind"] in ("message", "calculation")
        ][-8:],
        "message": message,
    }
    try:
        process = subprocess.run(
            ["node", str(_ROOT / "pi_bench/product_tutor.mjs")],
            input=json.dumps(payload, ensure_ascii=False), text=True, encoding="utf-8",
            capture_output=True, timeout=45, check=True,
        )
        result = json.loads(process.stdout)
        if not isinstance(result, dict) or not isinstance(result.get("text"), str) or not result["text"].strip():
            raise ValueError("Missing answer")
        return {"text": result["text"], "refs": result["refs"], "source": "live"}
    except (OSError, subprocess.SubprocessError, KeyError, ValueError) as exc:
        raise RuntimeError("导师服务未返回有效答复。请检查 Node、pi 依赖与模型端点后重试。") from exc
