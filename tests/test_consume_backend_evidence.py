import hashlib
import io
import json
import socket
import ssl
from pathlib import Path
from urllib.error import HTTPError, URLError
import zipfile

import pytest

from scripts import consume_backend_evidence as consumer
from scripts import verify_quality_evidence

REPO = 'owner/repo'
SHA = 'a' * 40
HEAD = 'b' * 40
BASE = 'c' * 40
NOW = '2026-11-14T12:00:00Z'
IDENTITY = {'event': 'pull_request', 'head_sha': HEAD, 'branch': 'feature', 'head_repo': REPO,
            'pr': 134, 'base_sha': BASE, 'base_ref': 'main', 'action': 'synchronize', 'sender': 42}


def run_record(**updates):
    return {'id': 40, 'workflow_id': 17, 'event': 'pull_request', 'head_sha': HEAD, 'head_branch': 'feature',
            'repository': {'full_name': REPO}, 'head_repository': {'full_name': REPO}, 'pull_requests': [],
            'display_title': f'qg:pr:134:{HEAD}:{BASE}', 'created_at': NOW, 'run_attempt': 1,
            'status': 'completed', 'conclusion': 'success', **updates}


def archive(identity=IDENTITY, checkout=SHA, run_id=40, attempt=1, *, contents=b'<coverage/>', digest=None, extra=None):
    stream = io.BytesIO()
    context = {'identity': identity, 'repository': REPO, 'checkout_sha': checkout, 'run_id': run_id, 'run_attempt': attempt}
    evidence = {'sha': checkout, 'sha256': digest or hashlib.sha256(contents).hexdigest()}
    with zipfile.ZipFile(stream, 'w') as out:
        out.writestr('backend-context.json', json.dumps(context))
        out.writestr('coverage.xml', contents)
        out.writestr('coverage.xml.evidence.json', json.dumps(evidence))
        if extra:
            out.writestr(extra, b'bad')
    return stream.getvalue()


def invoke(tmp_path, monkeypatch, *, runs=None, job=None, data=None, current=None, timeout=20, history=None):
    run = run_record()
    runs = runs if runs is not None else [run]
    job = job if job is not None else {'id': 70, 'run_id': 40, 'run_attempt': 1, 'name': 'Backend (pytest + Postgres)',
                                        'status': 'completed', 'conclusion': 'success'}
    data = data if data is not None else archive()
    def api(path):
        if path.endswith('/actions/workflows/quality-gate.yml'):
            return {'id': 17, 'state': 'active', 'path': '.github/workflows/quality-gate.yml'}
        if '/actions/workflows/17/runs?' in path:
            return {'workflow_runs': runs, 'total_count': len(runs)}
        if "/attempts/1/jobs?" in path:
            return history
        if '/jobs?' in path:
            return {'jobs': [job], 'total_count': 1}
        if path.endswith('/artifacts?per_page=100'):
            return {'artifacts': [{'id': 81, 'name': 'backend-coverage-xml', 'expired': False}], 'total_count': 1}
        if path.endswith('/actions/runs/40'):
            return current if current is not None else runs[-1]
        raise AssertionError(path)
    def verify(_args, *, check, cwd):
        verify_quality_evidence.verify(Path(cwd) / 'coverage.xml', SHA)
    monkeypatch.setattr(consumer.subprocess, 'run', verify)
    consumer.consume(api, lambda _: data, IDENTITY, REPO, SHA, tmp_path, consumer_created_at=NOW,
                     timeout=timeout, interval=0, sleep=lambda _: None)


def test_real_pr_metadata_empty_pr_list_succeeds_with_sealed_context(tmp_path, monkeypatch):
    invoke(tmp_path, monkeypatch)
    assert (tmp_path / 'coverage.xml').read_bytes() == b'<coverage/>'


@pytest.mark.parametrize('field,value', [('event', 'push'), ('head_sha', 'd' * 40), ('head_branch', 'other'),
                                          ('workflow_id', 99), ('repository', {'full_name': 'other/repo'}),
                                          ('head_repository', {'full_name': 'fork/repo'})])
def test_mismatched_api_identity_never_matches(field, value):
    assert not consumer.matches(run_record(**{field: value}), IDENTITY, REPO, 17)


@pytest.mark.parametrize('field,value', [('pr', 135), ('base_sha', 'f' * 40), ('head_repo', 'fork/repo')])
def test_wrong_pr_context_fails(tmp_path, monkeypatch, field, value):
    with pytest.raises(ValueError, match='artifact'):
        invoke(tmp_path, monkeypatch, data=archive(identity={**IDENTITY, field: value}))


@pytest.mark.parametrize('conclusion', ['failure', 'cancelled', 'timed_out', 'skipped'])
def test_whole_quality_gate_failure_blocks(tmp_path, monkeypatch, conclusion):
    with pytest.raises(ValueError, match='Quality Gate'):
        invoke(tmp_path, monkeypatch, runs=[run_record(conclusion=conclusion)])


def test_newer_failed_run_wins_over_older_success(tmp_path, monkeypatch):
    later = run_record(id=41, created_at='2026-11-14T12:00:10Z', conclusion='failure')
    with pytest.raises(ValueError, match='Quality Gate'):
        invoke(tmp_path, monkeypatch, runs=[run_record(), later])


def test_newer_other_pr_same_head_does_not_shadow_own_provider(tmp_path, monkeypatch):
    other = run_record(id=41, created_at='2026-11-14T12:00:10Z', conclusion='failure',
                       display_title=f'qg:pr:135:{HEAD}:{"d" * 40}')
    invoke(tmp_path, monkeypatch, runs=[other, run_record()])
    assert (tmp_path / 'coverage.xml').exists()


def test_other_pr_success_cannot_hide_own_provider_failure(tmp_path, monkeypatch):
    other = run_record(id=41, created_at='2026-11-14T12:00:10Z',
                       display_title=f'qg:pr:135:{HEAD}:{"d" * 40}')
    with pytest.raises(ValueError, match='Quality Gate'):
        invoke(tmp_path, monkeypatch, runs=[other, run_record(conclusion='failure')])


def test_rerun_only_sonar_accepts_successful_original_backend_attempt(tmp_path, monkeypatch):
    rerun = run_record(run_attempt=2)
    invoke(tmp_path, monkeypatch, runs=[rerun], job={'id': 70, 'run_id': 40, 'run_attempt': 1,
           'name': 'Backend (pytest + Postgres)', 'status': 'completed', 'conclusion': 'success'}, data=archive(attempt=1))


def test_rerun_backend_requires_new_backend_attempt(tmp_path, monkeypatch):
    rerun = run_record(run_attempt=2)
    job = {'id': 71, 'run_id': 40, 'run_attempt': 2, 'name': 'Backend (pytest + Postgres)',
           'status': 'completed', 'conclusion': 'success'}
    with pytest.raises(ValueError, match='artifact'):
        invoke(tmp_path, monkeypatch, runs=[rerun], job=job, data=archive(attempt=1))
    invoke(tmp_path, monkeypatch, runs=[rerun], job=job, data=archive(attempt=2))


@pytest.mark.parametrize('change', [{'conclusion': 'failure'}, {'conclusion': 'cancelled'}, {'run_attempt': None}, {'run_id': 41}])
def test_bad_latest_backend_blocks(tmp_path, monkeypatch, change):
    job = {'id': 70, 'run_id': 40, 'run_attempt': 1, 'name': 'Backend (pytest + Postgres)',
           'status': 'completed', 'conclusion': 'success', **change}
    with pytest.raises(ValueError):
        invoke(tmp_path, monkeypatch, job=job)


def test_tampered_sha_hash_and_zip_traversal_block(tmp_path, monkeypatch):
    for data in (archive(checkout='d' * 40), archive(digest='0' * 64), archive(extra='../escape')):
        with pytest.raises(ValueError):
            invoke(tmp_path, monkeypatch, data=data)
    assert not (tmp_path.parent / 'escape').exists()


def test_timeout_and_stale_runs_fail_closed(tmp_path, monkeypatch):
    with pytest.raises(TimeoutError):
        invoke(tmp_path, monkeypatch, runs=[], timeout=0)
    with pytest.raises(TimeoutError):
        invoke(tmp_path, monkeypatch, runs=[run_record(created_at='2026-11-13T12:00:00Z')], timeout=0)


def test_pr_merge_sha_is_distinct_from_head_sha():
    event = {'repository': {'full_name': REPO}, 'sender': {'id': 42}, 'action': 'synchronize', 'pull_request': {'number': 134,
             'head': {'sha': HEAD, 'ref': 'feature', 'repo': {'full_name': REPO}},
             'base': {'sha': BASE, 'ref': 'main', 'repo': {'full_name': REPO}}}}
    assert consumer.event_identity('pull_request', event, SHA, REPO, 'refs/pull/134/merge') == IDENTITY
    with pytest.raises(ValueError):
        consumer.event_identity('pull_request', event, SHA, REPO, 'refs/pull/135/merge')


def test_push_identity_is_branch_and_event_specific():
    event = {'repository': {'full_name': REPO}, 'sender': {'id': 42}, 'before': BASE, 'after': SHA}
    result = consumer.event_identity('push', event, SHA, REPO, 'refs/heads/develop')
    assert result == {'event': 'push', 'head_sha': SHA, 'branch': 'develop', 'head_repo': REPO, 'pr': None, 'before': BASE, 'sender': 42}
    push_run = run_record(event='push', head_sha=SHA, head_branch='develop', display_title=f'qg:push:develop:{SHA}')
    assert consumer.matches(push_run, result, REPO, 17)
    assert not consumer.matches({**push_run, 'display_title': f'qg:push:main:{SHA}'}, result, REPO, 17)
    with pytest.raises(ValueError):
        consumer.event_identity('push', event, SHA, REPO, 'refs/heads/feature')


def test_newer_attempt_or_provider_failure_during_download_blocks(tmp_path, monkeypatch):
    for current in (run_record(run_attempt=2), run_record(conclusion='failure'), run_record(status='in_progress')):
        with pytest.raises(ValueError, match='changed'):
            invoke(tmp_path, monkeypatch, current=current)


def test_no_redirect_credentials_and_untrusted_hosts(monkeypatch):
    requests = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, _size): return b'zip'
    class Opener:
        def open(self, request, timeout):
            requests.append(request)
            if len(requests) == 1:
                raise HTTPError(request.full_url, 302, 'redirect',
                                {'Location': 'https://safe.blob.core.windows.net/artifact?sig=secret'}, None)
            return Response()
    monkeypatch.setattr(consumer, 'build_opener', lambda *_: Opener())
    assert consumer.download('/repos/owner/repo/actions/artifacts/1/zip', 'token') == b'zip'
    assert requests[0].get_header('Authorization') == 'Bearer token'
    assert requests[1].get_header('Authorization') is None
    class UnsafeOpener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 302, 'redirect', {'Location': 'https://evil.invalid/path'}, None)
    monkeypatch.setattr(consumer, 'build_opener', lambda *_: UnsafeOpener())
    with pytest.raises(ValueError, match='Untrusted artifact host'):
        consumer.download('/repos/owner/repo/actions/artifacts/1/zip', 'token')


def test_workflow_wiring_preserves_existing_gates():
    root = Path(__file__).resolve().parents[1]
    ci = (root / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    quality = (root / '.github/workflows/quality-gate.yml').read_text(encoding='utf-8')
    assert "format('qg:pr:{0}:{1}:{2}'" in quality
    assert "format('qg:push:{0}:{1}'" in quality
    job = ci.split('  test:\n', 1)[1].split('  frontend-test:', 1)[0]
    assert 'python scripts/consume_backend_evidence.py' in job
    assert 'actions: read' in job and 'contents: read' in job
    assert 'services:' not in job and 'pytest --cov=' not in job
    assert all(item in job for item in ('Validate L3 mapping definitions', 'Upload coverage', 'Bandit security scan', 'Safety dependency check'))
    backend = quality.split('  backend:\n', 1)[1].split('  frontend:\n', 1)[0]
    assert 'PYTEST_REQUIRE_DB_STRICT: "1"' in backend and 'python -m app.seeds.inventory_seed' in backend
    assert all(item in backend for item in ('pytest -q --deselect', 'run_ki_service_coverage.py',
                                           'check_critical_backend_coverage.py', 'verify_quality_evidence.py --write',
                                           'consume_backend_evidence.py --write-context', 'backend-context.json', 'overwrite: true'))
    assert 'needs: [test, frontend-test,' in ci


def test_producer_context_supports_dispatch_without_consumer_fallback(tmp_path, monkeypatch):
    event = {'repository': {'full_name': REPO}, 'sender': {'id': 42}}
    assert consumer.event_identity('workflow_dispatch', event, SHA, REPO, 'refs/heads/feature') == {
        'event': 'workflow_dispatch', 'head_sha': SHA, 'branch': 'feature', 'head_repo': REPO, 'pr': None, 'sender': 42}
    with pytest.raises(ValueError):
        consumer.event_identity('workflow_dispatch', event, SHA, REPO, 'refs/tags/v1')


@pytest.mark.parametrize('error', [
    URLError(TimeoutError()), URLError(ConnectionResetError()),
    URLError(socket.gaierror(socket.EAI_AGAIN, 'temporary')),
    HTTPError('https://example.invalid/', 502, 'gateway', {}, None),
], ids=['timeout', 'reset', 'dns-again', 'http-502'])
def test_transient_api_read_retries_without_disclosing_urls(error, monkeypatch, capsys):
    delays = []
    monkeypatch.setattr(consumer.time, 'sleep', delays.append)

    class Opener:
        def open(self, request, timeout):
            if len(delays) < 2:
                raise error
            return io.BytesIO(b'{"id": 42}')

    monkeypatch.setattr(consumer, 'build_opener', lambda handler: Opener())
    assert consumer.get_api('/repos/owner/repo?marker=private-url', 'private-token') == {'id': 42}
    assert delays == [1, 2]
    log = capsys.readouterr().err
    assert 'private-' not in log and 'example.invalid' not in log


@pytest.mark.parametrize('error, delays', [
    (URLError(ssl.SSLCertVerificationError()), []),
    (URLError('unclassified'), []),
    (HTTPError('https://example.invalid/', 403, 'denied', {}, None), []),
    (HTTPError('https://example.invalid/', 503, 'unavailable', {}, None), [1, 2]),
], ids=['ssl', 'unclassified', 'http-403', 'http-503'])
def test_download_never_substitutes_missing_evidence(error, delays, monkeypatch):
    sleeps = []
    monkeypatch.setattr(consumer.time, 'sleep', sleeps.append)

    class Opener:
        def open(self, request, timeout):
            raise error

    monkeypatch.setattr(consumer, 'build_opener', lambda handler: Opener())
    with pytest.raises(URLError) as raised:
        consumer.download('/repos/owner/repo/actions/artifacts/1/zip', 'test')
    assert raised.value is error
    assert sleeps == delays


def test_api_errors_and_missing_artifact_fail_closed(tmp_path, monkeypatch):
    def fail_api(_path):
        raise HTTPError('https://api.github.com/', 401, 'unauthorized', {}, None)
    with pytest.raises(HTTPError):
        consumer.consume(fail_api, lambda _: b'', IDENTITY, REPO, SHA, tmp_path, consumer_created_at=NOW)
    calls = []
    def no_artifact(path):
        calls.append(path)
        if path.endswith('/actions/workflows/quality-gate.yml'):
            return {'id': 17, 'state': 'active', 'path': '.github/workflows/quality-gate.yml'}
        if '/actions/workflows/17/runs?' in path:
            return {'workflow_runs': [run_record()], 'total_count': 1}
        if '/jobs?' in path:
            return {'jobs': [{'id': 70, 'run_id': 40, 'run_attempt': 1, 'name': 'Backend (pytest + Postgres)',
                              'status': 'completed', 'conclusion': 'success'}], 'total_count': 1}
        return {'artifacts': [], 'total_count': 0}
    with pytest.raises(ValueError, match='Missing backend artifact'):
        consumer.consume(no_artifact, lambda _: b'', IDENTITY, REPO, SHA, tmp_path, consumer_created_at=NOW)


def test_bounded_archive_members_and_size():
    with pytest.raises(ValueError, match='Unexpected artifact'):
        consumer.read_evidence(archive(extra='../escape'))
    with pytest.raises(ValueError, match='Invalid artifact'):
        monkey = consumer.MAX_FILES
        try:
            consumer.MAX_FILES = 4
            consumer.read_evidence(archive())
        finally:
            consumer.MAX_FILES = monkey


def test_strict_db_job_reuses_its_single_declared_probe_and_canonical_roles():
    import yaml
    root = Path(__file__).resolve().parents[1]
    workflow = yaml.safe_load((root / ".github/workflows/pytest-postgres-require-db.yml").read_text(encoding="utf-8"))
    environment = workflow["env"]
    assert environment["DATABASE_URL"] == environment["TEST_DATABASE_URL"]
    assert environment["DATABASE_URL"].endswith("/valeo_probe")
    job = workflow["jobs"]["require-db"]
    assert list(job["services"]) == ["postgres"]
    assert job["services"]["postgres"]["env"]["POSTGRES_DB"] == "valeo_probe"
    steps = job["steps"]
    def command_index(*parts):
        matches = [index for index, step in enumerate(steps)
                   if all(part in step.get("run", "") for part in parts)]
        assert len(matches) == 1
        return matches[0]
    migrate = command_index("python scripts/init_db.py --nur-migrationen")
    rls = command_index("python scripts/rls_inventory.py")
    prepare = command_index("python scripts/init_db.py\n", "python scripts/provision_db_roles.py")
    physical = command_index("python scripts/generate_table_catalog.py")
    tests = command_index("pytest tests/ -m needs_live_db", "--no-cov")
    uploads = [index for index, step in enumerate(steps)
               if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    upload = uploads[0]
    assert migrate < rls < prepare < physical < tests < upload
    assert '--code-only' not in steps[rls]['run']
    assert '--nur-migrationen' not in steps[prepare]['run']
    assert '--url "$DATABASE_URL" --anwenden' in steps[prepare]['run']
    assert steps[upload].get('if') in (None, 'success()', '${{ success() }}')
    assert not any(steps[index].get('continue-on-error', False)
                   for index in (migrate, rls, prepare, physical, tests, upload))
    assert 'if' not in steps[tests]
    assert environment["PYTEST_REQUIRE_DB_STRICT"] == "1"


def test_workflow_contracts_fail_before_heavy_backend_without_duplicate_execution():
    import yaml
    root = Path(__file__).resolve().parents[1]
    jobs = yaml.safe_load((root / '.github/workflows/quality-gate.yml').read_text(encoding='utf-8'))['jobs']
    early = jobs['improvement-integrity']
    backend = jobs['backend']
    assert early['needs'] == ['path-guard']
    assert 'services' not in early
    assert {'secret-scan', 'improvement-integrity'} <= set(backend['needs'])
    runners = [step for step in early['steps']
               if 'tests/test_consume_backend_evidence.py' in step.get('run', '')]
    assert len(runners) == 1
    assert not runners[0].get('continue-on-error', False)
    assert '--noconftest' in runners[0]['run']
    assert runners[0]['run'].split().count('tests/test_consume_backend_evidence.py') == 1
    assert runners[0]['run'].split().count('tests/test_fsx003_quality_gate_wiring.py') == 1
    product = next(step['run'] for step in backend['steps'] if step.get('name') == 'Run tests')
    assert '--ignore=tests/test_consume_backend_evidence.py' in product
    assert '--ignore=tests/test_fsx003_quality_gate_wiring.py' in product


@pytest.mark.parametrize('change', [None, {'runner_id': 9}, {'head_sha': BASE}, {'steps': []},
                                    {'conclusion': 'failure'}, {'run_id': 41}, {'run_attempt': 2},
                                    {'completed_at': NOW}, {'created_at': '2026-12-31T15:59:00Z'}])
def test_copied_job_requires_original_execution(tmp_path, monkeypatch, change):
    original = dict(id=70, run_id=40, run_attempt=1, name='Backend (pytest + Postgres)',
                    status='completed', conclusion='success', runner_id=8, head_sha=SHA,
                    created_at='2026-12-31T14:18:59Z', started_at='2026-12-31T14:19:06Z',
                    completed_at='2026-12-31T15:02:32Z', steps=[{'name': 'pytest', 'conclusion': 'success'}])
    copied = dict(original, id=71, run_attempt=2, created_at='2026-12-31T15:58:44Z')
    history = {'jobs': [dict(original, **(change or {}))], 'total_count': 1}
    kwargs = dict(runs=[run_record(run_attempt=2)], job=copied, history=history)
    if change:
        with pytest.raises(ValueError, match='Missing or ambiguous'):
            invoke(tmp_path, monkeypatch, **kwargs)
    else:
        invoke(tmp_path, monkeypatch, **kwargs)
        assert (tmp_path / 'coverage.xml').read_bytes() == b'<coverage/>'
