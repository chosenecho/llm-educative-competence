"""Offline consistency checks for the M1 research inventory and reviewed numbers."""

import re
from pathlib import Path


DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "research" / "evidence.md"
BODY, INDEX = DOCUMENT.read_text(encoding="utf-8").split("## 参考文献索引")
REFERENCES = re.findall(r"^(\d+)\. (.+)$", INDEX, re.MULTILINE)


def test_research_inventory_is_complete_and_deduplicated():
    declared = re.search(r"共 (\d+) 篇核心文献 / (\d+) 组结构化条目", BODY)
    assert declared
    papers, entries = map(int, declared.groups())
    assert [int(n) for n, _ in REFERENCES] == list(range(1, papers + 1))
    sections = re.findall(r"^### ([1-5]\.\d+) ", BODY, re.MULTILINE)
    assert len(sections) == len(set(sections)) == entries
    identifiers = set()
    for _, citation in REFERENCES:
        link = re.search(r"\]\((https://(?:doi\.org/10\.|arxiv\.org/abs/|openreview\.net/forum\?id=)[^)]+)\)$", citation)
        assert link, citation
        identifier = link.group(1).casefold()
        assert identifier not in identifiers, citation
        identifiers.add(identifier)
        author = citation.split(",")[0]
        year = re.search(r"\((\d{4})\)", citation).group(1)
        assert any(author in line and year in line for line in BODY.splitlines()), citation


def test_kestin_article_and_time_comparison():
    section = BODY.split("### 1.8 ", 1)[1].split("\n---", 1)[0]
    citation = next(ref for _, ref in REFERENCES if ref.startswith("Kestin,"))
    for text in (section, citation):
        assert "Article 17458" in text
        assert "https://doi.org/10.1038/s41598-025-97652-6" in text
    # The DOI suffix is not the article number. Class time includes both tests.
    assert "Article 97652" not in BODY + INDEX
    timing = next(line for line in section.splitlines() if "49 分钟" in line)
    assert "平台" in timing and "中位数" in timing and "估算" in timing
    total, testing, learning = map(int, re.findall(r"(\d+) 分钟", timing)[1:])
    assert (total, testing, learning) == (75, 15, 60)
    assert total - testing == learning
    assert "即时" in section and "未验证" in section
