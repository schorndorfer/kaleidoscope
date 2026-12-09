"""A baseline of everything ``build-assets`` makes, so a refactor can prove it changed nothing
(docs/worlds/standard.md, G15; pl-8xw.1).

The build is deterministic, so the baseline is a hash of each file. The manifest is hashed
entry by entry, so a change names its asset, and without ``built_at``. Hashes are exact: a
different machine, or new versions of numpy or Pillow, may change them with no change here.
In that case, build the last good commit in the new setting and compare with that.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

MANIFEST = "manifest.json"


def fingerprint(assets_dir: Path) -> dict[str, str]:
    """The hash of every file under ``assets_dir``, and of every manifest entry
    (``manifest.json#<world>/<kind>/<id>``). ``manifest.json`` itself stands for the rest of
    the manifest: its other fields and the order of its entries."""
    hashes = {
        path.relative_to(assets_dir).as_posix(): _sha256(path.read_bytes())
        for path in assets_dir.rglob("*")
        if path.is_file()
    }
    manifest = json.loads((assets_dir / MANIFEST).read_text())
    del manifest["built_at"]
    names = [f"{a['world']}/{a['kind']}/{a['id']}" for a in manifest["assets"]]
    if len(set(names)) != len(names):
        raise ValueError("two manifest entries share a world, kind and id")
    for name, entry in zip(names, manifest["assets"], strict=True):
        hashes[f"{MANIFEST}#{name}"] = _hash_json(entry)
    hashes[MANIFEST] = _hash_json({**manifest, "assets": names})
    return dict(sorted(hashes.items()))


def compare(old: dict[str, str], new: dict[str, str]) -> list[str]:
    """What changed from ``old`` to ``new``, a line each; empty if nothing did. A file gone
    from one place and found unchanged in another has moved."""
    changes = [f"changed: {k}" for k in old.keys() & new.keys() if old[k] != new[k]]
    added = sorted(new.keys() - old.keys())
    for gone in sorted(old.keys() - new.keys()):
        to = next((k for k in added if new[k] == old[gone]), None)
        if to is None:
            changes.append(f"removed: {gone}")
        else:
            added.remove(to)
            changes.append(f"moved: {gone} -> {to}")
    return sorted(changes + [f"added: {k}" for k in added])


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash_json(value: Any) -> str:
    return _sha256(json.dumps(value, sort_keys=True).encode())
