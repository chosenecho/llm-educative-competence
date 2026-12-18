"""Load the three independent lanes of the Try Together test matrix.

Engineering regression lives next to each plugin. Product acceptance cards and
real-model evaluations live in this repository and use small Markdown records
so an AI can read one item without learning the scenario DSL.
"""
from dataclasses import dataclass
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE_DIR = ROOT / 'tests' / 'acceptance'
EVALUATION_DIR = ROOT / 'tests' / 'evaluations'
REGRESSION_DIR = 'scenarios'
ACCEPTANCE_SECTIONS = ('能力目标', '验收结果')


class MatrixLookupError(LookupError):
    """A requested case does not exist in its lane."""


@dataclass(frozen=True)
class Entry:
    id: str
    lane: str
    path: Path
    plugin: str | None = None
    text: str = ''
    covers: tuple[str, ...] = ()
    data: dict | None = None


def _read_entry(path, lane):
    text = path.read_text(encoding='utf-8-sig')
    heading = re.match(r'^---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.S)
    if not heading:
        raise ValueError(f'{path}: missing front matter')
    meta = {}
    for line in heading.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition(':')
        if not sep:
            raise ValueError(f'{path}: invalid front matter line: {line}')
        meta[key.strip()] = value.strip().strip('"\'')
    missing = [key for key in ('id', 'lane', 'plugin') if not meta.get(key)]
    if missing:
        raise ValueError(f'{path}: missing {", ".join(missing)}')
    if meta['lane'] != lane:
        raise ValueError(f'{path}: lane is {meta["lane"]!r}, expected {lane!r}')
    return Entry(id=meta['id'], lane=lane, plugin=meta['plugin'], path=path, text=text)


def _load_markdown(folder, lane):
    found, seen = [], set()
    for path in sorted(Path(folder).glob('*.md')):
        if path.name.startswith('_') or path.name.casefold() == 'readme.md':
            continue
        entry = _read_entry(path, lane)
        if entry.id in seen:
            raise ValueError(f'{path}: duplicate {lane} id {entry.id}')
        seen.add(entry.id)
        found.append(entry)
    return found


def load_acceptance(case=None):
    """Return acceptance cards, optionally selecting one card by exact id."""
    entries = _load_markdown(ACCEPTANCE_DIR, 'acceptance')
    return entries if case is None else select_entry(entries, case)


def load_evaluations(case=None):
    """Return real-model evaluation records, optionally selecting one id."""
    entries = _load_markdown(EVALUATION_DIR, 'evaluation')
    return entries if case is None else select_entry(entries, case)


def load_regression(folder):
    """Return scripted engineering regression scenarios from one repository."""
    import yaml

    found, seen = [], set()
    for path in sorted(Path(folder).glob('*.yaml')):
        data = yaml.safe_load(path.read_text(encoding='utf8'))
        if not isinstance(data, dict) or not isinstance(data.get('id'), str) or not data['id']:
            raise ValueError(f'{path}: scenario needs a string id')
        if data['id'] in seen:
            raise ValueError(f'{path}: duplicate regression id {data["id"]}')
        seen.add(data['id'])
        found.append(Entry(id=data['id'], lane='regression', path=path, covers=tuple(data.get('covers') or ()), data=data))
    return found


def _available(entries):
    if not entries:
        return '（暂无）'
    labels = []
    for entry in entries:
        aliases = [cover for cover in entry.covers if cover != entry.id]
        labels.append(f'{entry.id}（别名：{", ".join(aliases)}）' if aliases else entry.id)
    return '、'.join(labels)


def unknown_case(case, entries):
    return f'无此用例：{case}。可用编号：{_available(entries)}'


def select_entry(entries, case):
    matches = [entry for entry in entries if entry.id == case]
    if not matches:
        raise MatrixLookupError(unknown_case(case, entries))
    return matches


def select_regression(entries, case):
    matches = [entry for entry in entries if case == entry.id or case in entry.covers]
    if not matches:
        raise MatrixLookupError(unknown_case(case, entries))
    return matches


def pending_acceptance_sections(entry):
    """Return the acceptance sections still empty; skeleton cards are not runnable."""
    pending = []
    for title in ACCEPTANCE_SECTIONS:
        match = re.search(rf'^##[ \t]+{re.escape(title)}[ \t]*\r?\n(.*?)(?=^##[ \t]+|\Z)', entry.text, re.M | re.S)
        body = re.sub(r'<!--.*?-->', '', match.group(1) if match else '', flags=re.S)
        if not body.strip():
            pending.append(title)
    return tuple(pending)
