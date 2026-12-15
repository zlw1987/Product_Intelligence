import os
import sys
from collections import Counter

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import pytest


class _Capture:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items, config):
        self.items = list(items)


cap = _Capture()
code = pytest.main(["--collect-only", "-q", "tests", "-p", "no:cacheprovider", "--no-header", "-o", "addopts="], plugins=[cap])
assert code == 0, f"collection exited {code}"
items = sorted({item.nodeid for item in cap.items})
per_file = Counter(i.split("::")[0] for i in items)
node_out = sys.argv[1]
with open(node_out, "w", encoding="utf-8") as f:
    f.write("\n".join(items) + "\n")
per_out = sys.argv[2]
with open(per_out, "w", encoding="utf-8") as f:
    for path in sorted(per_file):
        f.write(f"{path}: {per_file[path]}\n")
print("total items:", len(items))
