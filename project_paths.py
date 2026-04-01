import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
APP_DIR = ROOT_DIR / "app"
PROJECT_KEY_DIR = ROOT_DIR / "client_keys"
PUBLIC_CTX_PATH = PROJECT_KEY_DIR / "ctx_public.bin"
LEGACY_SECRET_CTX_PATH = PROJECT_KEY_DIR / "ctx_secret.bin"
CLIENT_SECRET_DIR = Path.home() / ".medical_he_client"
SECRET_CTX_PATH = CLIENT_SECRET_DIR / "ctx_secret.bin"
BENCHMARK_RESULTS_PATH = ROOT_DIR / "benchmark_results.csv"
BENCHMARK_SUMMARY_PATH = ROOT_DIR / "benchmark_summary.csv"

_db_path = Path(os.getenv("MEDICAL_HE_DB_PATH", str(ROOT_DIR / "app.db"))).expanduser()
if not _db_path.is_absolute():
    _db_path = (ROOT_DIR / _db_path).resolve()

DATABASE_PATH = _db_path
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


def ensure_key_dirs() -> None:
    PROJECT_KEY_DIR.mkdir(parents=True, exist_ok=True)
    CLIENT_SECRET_DIR.mkdir(parents=True, exist_ok=True)


def resolve_secret_context_path() -> Path:
    if SECRET_CTX_PATH.exists():
        return SECRET_CTX_PATH
    if LEGACY_SECRET_CTX_PATH.exists():
        return LEGACY_SECRET_CTX_PATH
    return SECRET_CTX_PATH


def using_legacy_secret_path() -> bool:
    return not SECRET_CTX_PATH.exists() and LEGACY_SECRET_CTX_PATH.exists()
