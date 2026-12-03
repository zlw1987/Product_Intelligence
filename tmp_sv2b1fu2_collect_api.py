import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import pytest


class _Capture:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items, config):
        self.items = list(items)


cap = _Capture()
code = pytest.main(["--collect-only", "-q", "tests", "-p", "no:cacheprovider"], plugins=[cap])
assert code == 0, f"collection exited {code}"
items = sorted({item.nodeid for item in cap.items})
print("total items:", len(items))
out = sys.argv[1] if len(sys.argv) > 1 else "tmp_sv2b1fu2_col_base_nodes.txt"
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(items) + "\n")
