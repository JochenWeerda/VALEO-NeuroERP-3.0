from pathlib import Path


WORKFLOW = Path(".github/workflows/runtime-sweep.yml")


def test_runtime_sweep_provisions_directory_before_backend_start():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    provision = workflow.index("python scripts/provision_db_roles.py --url \\\"$DATABASE_URL\\\" --anwenden")
    grants = workflow.index("python scripts/provision_portal_directory_reads.py --url \\\"$DATABASE_URL\\\" --apply")
    backend = workflow.index("      - name: Start backend")
    assert provision < grants < backend
    assert 'SYSTEM_DATABASE_URL=postgresql://valeo_system:$directory_password@127.0.0.1:5432/valeo_sweep' in workflow
    assert '>> "$GITHUB_ENV"' in workflow


def test_runtime_sweep_keeps_directory_credentials_ephemeral():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert 'echo "::add-mask::$directory_password"' in workflow
    assert 'unset directory_password' in workflow
