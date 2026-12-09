"""Erzeugt model.js (Vorschlag B „Stele“) für index.html aus gehaeuse_alternativen_vorschau.py."""
import collections
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g", HERE.parent / "gehaeuse_alternativen_vorschau.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
groups = collections.defaultdict(list)
for m, c in g.variant_b()[0]:
    t = m.extract_surface(algorithm="dataset_surface").triangulate()
    groups[c].append(t.points[t.faces.reshape(-1, 4)[:, 1:]].reshape(-1, 3))
out = []
for c, arrs in groups.items():
    a = np.concatenate(arrs)
    a = np.stack([a[:, 0] - 160, a[:, 2], -a[:, 1] + 50], axis=1)   # three.js: y oben, z nach vorn
    out.append({"c": c, "p": np.round(a * 10).astype(int).ravel().tolist()})
(HERE / "model.js").write_text("window.MODEL=" + json.dumps(out, separators=(",", ":")) + ";")
print(HERE / "model.js")
