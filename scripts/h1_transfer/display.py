"""Normalize the list markers Chromium renders outside innerText."""
import re


def unlist(answer):
    return re.sub(r"(?m)^ {0,3}(?:[1-9][0-9]*[.]|[-*+])[ \t]+", "", answer)
