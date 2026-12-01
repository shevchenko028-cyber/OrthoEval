"""End-to-end authorization tests with the synthetic local provider."""

from copy import deepcopy

import pytest

from orthoeval.annotation import build_packets
from orthoeval.dataset import _read_json
from orthoeval.evaluation_analysis import analyze
from orthoeval.experiment import authorize, run_authorized, verify_authorization
from orthoeval.freeze import _digest
from test_evaluation_runner import FixtureProvider, setup_plan


def approve(setup_plan, provider, root):
    return authorize(*setup_plan, provider, root,
                     authorized_by="synthetic-test-fixture", acknowledge_policy=True)


def test_authorization_metadata_only(setup_plan, tmp_path):
    provider = FixtureProvider()
    path, envelope = approve(setup_plan, provider, tmp_path)
    assert _read_json(path) == envelope
    assert envelope["planned_attempts"] == 60
    assert not provider.generated
    assert provider.calls == ["/api/tags", "/api/version", "/api/tags"]
    record = verify_authorization(envelope, setup_plan[1], setup_plan[3],
                                  envelope["authorization_sha256"])
    assert record.authorized_by == "synthetic-test-fixture"
    assert envelope["implementation"]["source_sha256"]["experiment.py"]
    assert not (tmp_path / "evaluation_runs").exists()


def test_explicit_acknowledgment(setup_plan, tmp_path):
    provider = FixtureProvider()
    with pytest.raises(ValueError, match="acknowledgment"):
        authorize(*setup_plan, provider, tmp_path,
                  authorized_by="fixture", acknowledge_policy=False)
    assert not provider.calls and not list(tmp_path.iterdir())


def test_no_authorization_no_generation(setup_plan, tmp_path):
    provider = FixtureProvider()
    with pytest.raises(FileNotFoundError):
        run_authorized(*setup_plan, provider, tmp_path,
                       authorization_sha="0" * 64)
    assert not provider.calls and not provider.generated


def test_wrong_or_tampered_authorization(setup_plan, tmp_path):
    path, envelope = approve(setup_plan, FixtureProvider(), tmp_path)
    provider = FixtureProvider()
    with pytest.raises(ValueError, match="Authorization fingerprint"):
        run_authorized(*setup_plan, provider, tmp_path,
                       authorization_sha="0" * 64)
    tampered = deepcopy(envelope)
    tampered["authorization"]["authorized_by"] = "different"
    with pytest.raises(ValueError, match="Authorization fingerprint"):
        verify_authorization(tampered, setup_plan[1], setup_plan[3],
                             envelope["authorization_sha256"])
    assert not provider.calls and not provider.generated


def test_implementation_drift_rejected(setup_plan, tmp_path, monkeypatch):
    _, envelope = approve(setup_plan, FixtureProvider(), tmp_path)
    import orthoeval.experiment as experiment
    monkeypatch.setattr(experiment, "implementation_identity", lambda: {})
    provider = FixtureProvider()
    with pytest.raises(ValueError, match="Implementation or runtime changed"):
        run_authorized(*setup_plan, provider, tmp_path,
                       authorization_sha=envelope["authorization_sha256"])
    assert not provider.calls and not provider.generated


def test_authorization_no_overwrite(setup_plan, tmp_path):
    path, envelope = approve(setup_plan, FixtureProvider(), tmp_path)
    other = FixtureProvider()
    with pytest.raises(FileExistsError):
        approve(setup_plan, other, tmp_path)
    assert _read_json(path) == envelope
    assert not other.calls


def test_full_fixture_collection_to_analysis(setup_plan, tmp_path):
    _, envelope = approve(setup_plan, FixtureProvider(), tmp_path)
    provider = FixtureProvider(fail_at=1)
    folder, summary = run_authorized(*setup_plan, provider, tmp_path,
                                     authorization_sha=envelope["authorization_sha256"])
    assert len(provider.generated) == 60
    assert summary["planned_attempts"] == 60
    assert summary["attempt_status_counts"] == {"failed": 1, "success": 59}
    assert summary["clinical_reviews"] == 0
    assert _read_json(folder / "collection_summary.json") == summary
    assert _digest({k: v for k, v in summary.items() if k != "collection_sha256"}) == summary["collection_sha256"]
    journal = _read_json(folder / "manifest.json")
    packet = build_packets(*setup_plan, journal)
    assert packet["journal_sha256"] == summary["journal_sha256"]
    report = analyze(*setup_plan, journal, packet["annotations"])
    result = next(iter(report["models"].values()))["threshold_results"]["8"]
    assert result["unresolved"] == 20
    assert result["complete_triplet_case_weighted"]["mean"] is None
    other = FixtureProvider()
    with pytest.raises(FileExistsError, match="Run already exists"):
        run_authorized(*setup_plan, other, tmp_path,
                       authorization_sha=envelope["authorization_sha256"])
    assert not other.calls and not other.generated


def test_interrupted_run_cannot_be_restarted(setup_plan, tmp_path):
    _, envelope = approve(setup_plan, FixtureProvider(), tmp_path)
    kwargs = {"authorization_sha": envelope["authorization_sha256"]}
    with pytest.raises(KeyboardInterrupt):
        run_authorized(*setup_plan, FixtureProvider(interrupt_at=0),
                       tmp_path, **kwargs)
    folder = tmp_path / "evaluation_runs" / setup_plan[3]
    assert _read_json(folder / "manifest.json")["status"] == "interrupted"
    assert not (folder / "collection_summary.json").exists()
    with pytest.raises(FileExistsError):
        run_authorized(*setup_plan, FixtureProvider(), tmp_path, **kwargs)
