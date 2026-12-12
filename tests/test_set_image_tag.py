"""The GitOps deploy step: rewriting an overlay's image tags."""

import shutil
from pathlib import Path

import pytest

from scripts.set_image_tag import ROOT, set_tag


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for env in ("dev", "prod"):
        dst = tmp_path / "deploy" / "overlays" / env
        dst.mkdir(parents=True)
        shutil.copy(ROOT / "deploy" / "overlays" / env / "kustomization.yaml", dst)
    return tmp_path


def test_sets_both_images_and_nothing_else(repo):
    before = (repo / "deploy/overlays/prod/kustomization.yaml").read_text()
    assert set_tag("prod", "1.2.3", root=repo) is True
    after = (repo / "deploy/overlays/prod/kustomization.yaml").read_text()
    assert after.count("newTag: 1.2.3") == 2
    changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines(), strict=True) if a != b]
    assert len(changed) == 2 and all("newTag" in b for _, b in changed)
    assert set_tag("prod", "1.2.3", root=repo) is False  # idempotent


@pytest.mark.parametrize("tag", ["", "-x", "a b", "1.0;rm -rf /", "x" * 129])
def test_rejects_invalid_tags(repo, tag):
    with pytest.raises(SystemExit):
        set_tag("dev", tag, root=repo)


def test_rejects_unknown_environment(repo):
    with pytest.raises(SystemExit):
        set_tag("staging", "1.0.0", root=repo)
