from pathlib import Path


INIT_DB = Path("scripts/init_db.py")


def test_init_db_honours_database_url_from_runtime_job():
    source = INIT_DB.read_text(encoding="utf-8")
    assert 'os.environ.get("DATABASE_URL"' in source
    assert 'postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_neuro_erp' in source
