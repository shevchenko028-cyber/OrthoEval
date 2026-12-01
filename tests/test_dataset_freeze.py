"""Dataset freeze tests use synthetic fixture attestations; no real approvals."""

from pathlib import Path
import shutil

import pytest

from orthoeval.audit import DEVELOPMENT_IDS, EVALUATION_IDS
from orthoeval.dataset import load_pair, require_evaluation_ready
from orthoeval.final_candidate import build_final
from orthoeval.freeze import freeze, verify_candidate, verify_frozen

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def candidate(tmp_path_factory):
    path = tmp_path_factory.mktemp("freeze-source") / "candidate"
    report = build_final(ROOT, path)
    return path, report["candidate_sha256"]


@pytest.fixture(scope="module")
def frozen(tmp_path_factory, candidate):
    source, digest = candidate
    output = tmp_path_factory.mktemp("freeze-output") / "dataset"
    manifest = freeze(source, output, approve_sha256=digest,
                      reviewer_id="synthetic-test-fixture",
                      acknowledge_limitations=True)
    return output, manifest


def test_candidate_integrity(candidate):
    path, digest = candidate
    verified = verify_candidate(path, digest)
    assert len(verified["file_sha256"]) == 65
    assert verified["candidate_sha256"] == digest
    with pytest.raises(ValueError, match="fingerprint"):
        verify_candidate(path, "0" * 64)


def test_explicit_attestation_required(candidate, tmp_path):
    path, digest = candidate
    out = tmp_path / "dataset"
    with pytest.raises(ValueError, match="attestation"):
        freeze(path, out, approve_sha256=digest, reviewer_id="",
               acknowledge_limitations=True)
    with pytest.raises(ValueError, match="attestation"):
        freeze(path, out, approve_sha256=digest, reviewer_id="fixture",
               acknowledge_limitations=False)
    assert not out.exists()


def test_frozen_manifest_and_statuses(frozen, candidate):
    path, manifest = frozen
    source, digest = candidate
    assert verify_frozen(path, manifest["manifest_sha256"]) == manifest
    assert manifest["approval"]["candidate_sha256"] == digest
    assert manifest["approval"]["case_ids"] == list(EVALUATION_IDS)
    assert manifest["approval"]["independent_validation"] is False
    assert manifest["inference_authorized"] is False
    assert len(manifest["frozen_file_sha256"]) == 65
    for cid in EVALUATION_IDS:
        a, b = load_pair(path / "data" / f"{cid}.json",
                         path / "docs" / f"{cid}_reference.json")
        require_evaluation_ready(a)
        assert a.status == b.status == "clinically_reviewed"
        orig, _ = load_pair(source / "data" / f"{cid}.json",
                            source / "docs" / f"{cid}_reference.json")
        assert orig.status == "draft_pending_clinical_review"
        assert orig.variants == a.variants
        rel = f"docs/{cid}_cmir.json"
        assert (path / rel).read_bytes() == (source / rel).read_bytes()
    for cid in DEVELOPMENT_IDS:
        for rel in (f"data/{cid}.json", f"docs/{cid}_reference.json"):
            assert (path / rel).read_bytes() == (source / rel).read_bytes()
    for rel in manifest["approved_candidate_file_sha256"]:
        assert (path / "provenance" / "approved_candidate" / rel).read_bytes() == (source / rel).read_bytes()
    assert verify_candidate(source, digest)["candidate_sha256"] == digest


def test_external_manifest_pin(frozen):
    path, _ = frozen
    with pytest.raises(ValueError, match="manifest fingerprint"):
        verify_frozen(path, "0" * 64)


def test_frozen_tamper_detected(frozen, tmp_path):
    path, manifest = frozen
    out = tmp_path / "copy"
    shutil.copytree(path, out)
    p = out / "data" / "ORTHO-003.json"
    p.write_bytes(p.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Frozen file fingerprint"):
        verify_frozen(out, manifest["manifest_sha256"])


def test_approved_source_tamper_detected(frozen, tmp_path):
    path, manifest = frozen
    out = tmp_path / "copy"
    shutil.copytree(path, out)
    p = out / "provenance" / "approved_candidate" / "data" / "ORTHO-003.json"
    p.write_bytes(p.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Approved source fingerprint"):
        verify_frozen(out, manifest["manifest_sha256"])


def test_modified_candidate_rejected(candidate, tmp_path):
    path, digest = candidate
    out = tmp_path / "copy"
    shutil.copytree(path, out)
    p = out / "docs" / "ORTHO-003_cmir.json"
    p.write_bytes(p.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Candidate fingerprint"):
        freeze(out, tmp_path / "dataset", approve_sha256=digest,
               reviewer_id="fixture", acknowledge_limitations=True)


def test_no_overwrite(candidate, frozen):
    source, digest = candidate
    path, _ = frozen
    with pytest.raises(ValueError, match="Output already exists"):
        freeze(source, path, approve_sha256=digest, reviewer_id="fixture",
               acknowledge_limitations=True)
