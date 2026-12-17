import importlib.util

for x in ["pymupdf", "torch", "PIL"]:
    print(x, bool(importlib.util.find_spec(x)))
