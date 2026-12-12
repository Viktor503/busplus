"""Point an environment's overlay at an image tag (the GitOps "deploy" step).

    python scripts/set_image_tag.py dev sha-1a2b3c4
    python scripts/set_image_tag.py prod 1.2.0

Rewrites the newTag of both BusPlus images in deploy/overlays/<env>/
kustomization.yaml. The release, promote and rollback workflows commit the
result; Argo CD then makes the cluster match.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")  # Docker tag grammar


def set_tag(env: str, tag: str, root: Path = ROOT) -> bool:
    if env not in {"dev", "prod"}:
        raise SystemExit(f"unknown environment {env!r}")
    if not TAG_RE.match(tag):
        raise SystemExit(f"invalid image tag {tag!r}")
    path = root / "deploy" / "overlays" / env / "kustomization.yaml"
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(newName: ghcr\.io/viktor503/busplus-(?:api|web)\n\s+newTag: ).*")
    new, count = pattern.subn(lambda m: m.group(1) + tag, text)
    if count != 2:
        raise SystemExit(f"expected 2 image entries in {path}, found {count}")
    path.write_text(new, encoding="utf-8", newline="\n")
    return new != text


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    changed = set_tag(sys.argv[1], sys.argv[2])
    print(("updated" if changed else "unchanged") + f": {sys.argv[1]} -> {sys.argv[2]}")
