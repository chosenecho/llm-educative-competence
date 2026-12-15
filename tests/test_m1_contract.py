"""Guard the shared public JSON contract against code, docs and M2 pack drift."""

import json
import re
from pathlib import Path

import pytest

from src.learning import load_json, validate_m2_sample_pack, validate_task_bank
from src.learning.contract import TASK_FIELDS
from src.learning.rotation import prepare_fixed_advice

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/learning_v1"
DICTIONARY = (ROOT / "docs/measurement/data-dictionary-v1.md").read_text(encoding="utf-8")


@pytest.fixture
def bank():
    return load_json(DATA / "tasks_v1.json")


def test_dictionary_is_the_exact_public_task_contract(bank):
    section = DICTIONARY.split("### 3.1 ", 1)[1].split("### 3.2 ", 1)[0]
    rows = re.findall(r"^\| `(\w+)` \| (\w+) \| 是 \|", section, re.M)
    types = {"array": list, "string": str, "object": dict, "integer": int}
    assert len(rows) == len(TASK_FIELDS)
    assert dict(rows).keys() == TASK_FIELDS
    for task in bank["tasks"]:
        assert task.keys() == TASK_FIELDS
        for name, kind in rows:
            assert type(task[name]) is types[kind], (task["task_id"], name)
        assert json.loads(json.dumps(task, ensure_ascii=False)) == task


def test_documented_example_matches_scheduled_material_and_advice(bank):
    example = json.loads(DICTIONARY.split("```json", 1)[1].split("```", 1)[0])
    attempt = example["learner_attempt"]
    _, audit = prepare_fixed_advice(bank, "Cohort_7", attempt["timepoint"])
    assert audit["task_id"] == attempt["task_id"] == example["rubric_rating"]["task_id"]
    assert audit["display_to_advice_id"]["建议 C"] == attempt["fixed_advice_adopted_id"]
    assert example["evidence_record"]["task_id"] == attempt["task_id"]


@pytest.mark.parametrize("problem, expected", [
    ("legacy", "field mismatch"),
    ("slot", "inconsistent with set_id"),
    ("cell", "missing declared columns"),
    ("column", "duplicate table columns"),
])
def test_task_storage_drift_rejected(bank, problem, expected):
    task = bank["tasks"][0]
    table = task["stimulus"]["tables"][0]
    if problem == "legacy":
        task["prompt_question"] = task.pop("learner_prompt")
    elif problem == "slot":
        task["default_phase"] = "immediate"
    elif problem == "cell":
        del table["rows"][0]["cells"][table["columns"][0]]
    else:
        table["columns"].append(table["columns"][0])
    assert any(expected in error for error in validate_task_bank(bank))


@pytest.mark.parametrize("problem, expected", [
    ("task", "concepts"), ("title", "stimulus_summary.title"), ("advice", "fixed_ai_advice_ids"),
    ("identity", "learner_id"), ("event", "attempt_id"), ("source", "source_refs"),
    ("duplicate", "duplicate event_id"), ("recommendation", "own event_log"),
])
def test_development_pack_cannot_drift_from_bank_or_link_another_user(bank, problem, expected):
    pack = load_json(DATA / "m2_dev_sample_pack.json")
    sample = pack["sample_tasks"][0]
    first, second = pack["sample_learner_records"]
    event = first["event_log"][0]
    other = second["event_log"][0]
    if problem == "task":
        sample["concepts"].pop()
    elif problem == "title":
        sample["stimulus_summary"]["title"] = "Different"
    elif problem == "advice":
        sample["fixed_ai_advice_ids"][0] = "OTHER-ADV1"
    elif problem == "identity":
        first["learner_id"] = second["learner_id"]
    elif problem == "event":
        event["attempt_id"] = other["attempt_id"]
    elif problem == "source":
        event["source_refs"] = other["source_refs"]
    elif problem == "duplicate":
        event["event_id"] = other["event_id"]
    else:
        first["next_step_recommendation"]["evidence_basis_refs"] = [other["event_id"]]
    assert any(expected in error for error in validate_m2_sample_pack(pack, bank))
