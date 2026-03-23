import csv
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.db.database import Base, SessionLocal, engine
from app.db.models import Measurement, Patient
from app.he import decrypt_number_demo, encrypt_number_demo
from app.he_server import add_ciphertexts
from project_paths import PUBLIC_CTX_PATH, resolve_secret_context_path, using_legacy_secret_path


app = FastAPI(title="Aplikacja HE dla danych medycznych")

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

Base.metadata.create_all(bind=engine)

MEASUREMENT_KINDS: dict[str, str] = {
    "glucose": "Glukoza",
    "pressure_sys": "Cisnienie skurczowe",
    "heart_rate": "Tetno",
}


class DashboardStat(TypedDict):
    label: str
    value: int


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def cipher_preview(value: str, head: int = 24, tail: int = 16) -> str:
    if len(value) <= head + tail + 3:
        return value
    return f"{value[:head]}...{value[-tail:]}"


def kind_label(kind: str) -> str:
    return MEASUREMENT_KINDS.get(kind, kind)


templates.env.filters["cipher_preview"] = cipher_preview
templates.env.filters["kind_label"] = kind_label


NAV: list[dict[str, str]] = [
    {"href": "/", "label": "Panel glowny"},
    {"href": "/patients", "label": "Pacjenci"},
    {"href": "/measurements", "label": "Pomiary"},
    {"href": "/he", "label": "Agregacje HE"},
    {"href": "/benchmark", "label": "Wydajnosc"},
]


def common_context(request: Request, active: str) -> dict[str, Any]:
    return {
        "request": request,
        "nav": NAV,
        "active": active,
        "app_name": "Aplikacja HE dla danych medycznych",
        "error": None,
        "success": None,
    }


def key_status() -> dict[str, str | bool]:
    public_exists = PUBLIC_CTX_PATH.exists()
    secret_path = resolve_secret_context_path()
    secret_exists = secret_path.exists()
    return {
        "public_exists": public_exists,
        "secret_exists": secret_exists,
        "secret_path": str(secret_path),
        "legacy_secret": using_legacy_secret_path(),
    }


def load_patients(db: Session) -> list[Patient]:
    return db.query(Patient).order_by(Patient.name.asc()).all()


def load_measurements(db: Session) -> list[Measurement]:
    return (
        db.query(Measurement)
        .options(joinedload(Measurement.patient))
        .order_by(Measurement.taken_at.desc())
        .limit(200)
        .all()
    )


def build_dashboard_stats(db: Session) -> list[DashboardStat]:
    patient_count = db.query(Patient).count()
    measurement_count = db.query(Measurement).count()
    he_ops_count = 0

    summary_path = Path("benchmark_summary.csv")
    if summary_path.exists():
        with summary_path.open(encoding="utf-8", newline="") as handle:
            he_ops_count = sum(1 for _ in csv.DictReader(handle))

    return [
        {"label": "Pacjenci", "value": patient_count},
        {"label": "Pomiary", "value": measurement_count},
        {"label": "Serie benchmarku", "value": he_ops_count},
    ]


def build_dashboard_events(db: Session) -> list[str]:
    events: list[str] = []
    latest_measurements = (
        db.query(Measurement)
        .order_by(Measurement.taken_at.desc())
        .limit(3)
        .all()
    )
    for measurement in latest_measurements:
        events.append(
            f"Dodano pomiar {kind_label(measurement.kind)} dla pacjenta #{measurement.patient_id}."
        )

    if Path("benchmark_summary.csv").exists():
        events.append("Dostepne sa wyniki porownania wydajnosci HE i plaintext.")

    if not events:
        events.append("Brak danych startowych. Dodaj pacjentow i pomiary, aby rozpoczac demo.")

    return events


def dashboard_quickstart() -> list[str]:
    return [
        ".\\.venv\\Scripts\\python.exe client\\client.py keygen",
        ".\\.venv\\Scripts\\python.exe seed_demo.py --reset",
        ".\\.venv\\Scripts\\python.exe run_benchmark_reps.py",
        ".\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload",
    ]


def benchmark_overview(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    if not rows:
        return [
            {"label": "Scenariusze", "value": "0"},
            {"label": "Najmniejszy narzut", "value": "-"},
            {"label": "Najwiekszy narzut", "value": "-"},
        ]

    ratios = [float(row["ratio"]) for row in rows]
    return [
        {"label": "Scenariusze", "value": str(len(rows))},
        {"label": "Najmniejszy narzut", "value": f"x{min(ratios):.0f}"},
        {"label": "Najwiekszy narzut", "value": f"x{max(ratios):.0f}"},
    ]


def plausible_measurement_range(kind: str) -> tuple[float, float]:
    ranges = {
        "glucose": (0.0, 1000.0),
        "pressure_sys": (0.0, 400.0),
        "heart_rate": (0.0, 250.0),
    }
    return ranges.get(kind, (-1_000_000.0, 1_000_000.0))


def is_plausible_demo_value(kind: str, value: float, count: int, mode: str) -> bool:
    low, high = plausible_measurement_range(kind)
    if mode == "sum":
        return (low * max(count, 1)) <= value <= (high * max(count, 1))
    return low <= value <= high


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    ctx = common_context(request, active="/")
    ctx.update(
        {
            "stats": build_dashboard_stats(db),
            "events": build_dashboard_events(db),
            "key_status": key_status(),
            "quickstart": dashboard_quickstart(),
        }
    )
    return templates.TemplateResponse("dashboard.html", ctx)


@app.get("/patients", response_class=HTMLResponse)
def patients(request: Request, db: Session = Depends(get_db)):
    ctx = common_context(request, active="/patients")
    ctx["patients"] = db.query(Patient).order_by(Patient.id.desc()).all()
    if request.query_params.get("created") == "1":
        ctx["success"] = "Pacjent zostal dodany."
    return templates.TemplateResponse("patients.html", ctx)


@app.post("/patients", response_class=HTMLResponse)
def patients_create(
    request: Request,
    name: str = Form(...),
    note: str = Form(""),
    db: Session = Depends(get_db),
):
    ctx = common_context(request, active="/patients")
    ctx["patients"] = db.query(Patient).order_by(Patient.id.desc()).all()

    clean_name = name.strip()
    if len(clean_name) < 2:
        ctx["error"] = "Imie i nazwisko musi miec co najmniej 2 znaki."
        return templates.TemplateResponse("patients.html", ctx, status_code=400)

    patient = Patient(name=clean_name, note=(note.strip() or None))
    db.add(patient)
    db.commit()
    return RedirectResponse(url="/patients?created=1", status_code=303)


@app.get("/measurements", response_class=HTMLResponse)
def measurements(request: Request, db: Session = Depends(get_db)):
    ctx = common_context(request, active="/measurements")
    ctx["patients"] = load_patients(db)
    ctx["measurements"] = load_measurements(db)
    ctx["measurement_kinds"] = MEASUREMENT_KINDS
    ctx["key_status"] = key_status()
    if request.query_params.get("created") == "1":
        ctx["success"] = "Pomiar zostal zapisany."
    return templates.TemplateResponse("measurements.html", ctx)


@app.post("/measurements", response_class=HTMLResponse)
def measurements_create(
    request: Request,
    patient_id: int = Form(...),
    kind: str = Form(...),
    value: str = Form(...),
    taken_at: str = Form(""),
    db: Session = Depends(get_db),
):
    ctx = common_context(request, active="/measurements")
    ctx["patients"] = load_patients(db)
    ctx["measurements"] = load_measurements(db)
    ctx["measurement_kinds"] = MEASUREMENT_KINDS
    ctx["key_status"] = key_status()

    if db.get(Patient, patient_id) is None:
        ctx["error"] = "Wybrany pacjent nie istnieje."
        return templates.TemplateResponse("measurements.html", ctx, status_code=400)

    if kind not in MEASUREMENT_KINDS:
        ctx["error"] = "Wybrano nieobslugiwany typ pomiaru."
        return templates.TemplateResponse("measurements.html", ctx, status_code=400)

    dt = None
    if taken_at.strip():
        try:
            dt = datetime.fromisoformat(taken_at)
        except ValueError:
            ctx["error"] = "Nieprawidlowy format daty pomiaru."
            return templates.TemplateResponse("measurements.html", ctx, status_code=400)

    numeric_value_raw = value.strip().replace(",", ".")
    try:
        numeric_value = float(numeric_value_raw)
    except ValueError:
        ctx["error"] = "Wartosc pomiaru musi byc poprawna liczba, np. 98 lub 98.5."
        return templates.TemplateResponse("measurements.html", ctx, status_code=400)

    try:
        encrypted_value = encrypt_number_demo(numeric_value)
    except Exception as exc:
        ctx["error"] = f"Nie udalo sie zaszyfrowac pomiaru: {exc}"
        return templates.TemplateResponse("measurements.html", ctx, status_code=500)

    measurement = Measurement(
        patient_id=patient_id,
        kind=kind.strip(),
        value=encrypted_value,
        taken_at=dt or datetime.utcnow(),
    )
    db.add(measurement)
    db.commit()
    return RedirectResponse(url="/measurements?created=1", status_code=303)


@app.get("/he", response_class=HTMLResponse)
def he(request: Request, db: Session = Depends(get_db)):
    ctx = common_context(request, active="/he")
    ctx["patients"] = load_patients(db)
    ctx["result_title"] = None
    ctx["key_status"] = key_status()
    ctx["measurement_kinds"] = MEASUREMENT_KINDS
    return templates.TemplateResponse("he.html", ctx)


@app.get("/benchmark", response_class=HTMLResponse)
def benchmark(request: Request):
    ctx = common_context(request, active="/benchmark")
    summary_path = Path("benchmark_summary.csv")
    bench: list[dict[str, str]] = []

    if summary_path.exists():
        with summary_path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                n = int(row["n"])
                plain_ms = float(row["t_plain_mean_ms"])
                enc_ms = float(row["t_enc_mean_ms"])
                he_ms = float(row["t_he_mean_ms"])
                dec_ms = float(row["t_dec_mean_ms"])
                error = float(row["error_mean"])
                ratio = (he_ms / plain_ms) if plain_ms else 0.0
                bench.append(
                    {
                        "n": str(n),
                        "plaintext_ms": f"{plain_ms:.4f}",
                        "enc_ms": f"{enc_ms:.2f}",
                        "he_ms": f"{he_ms:.2f}",
                        "dec_ms": f"{dec_ms:.2f}",
                        "error": f"{error:.3e}",
                        "ratio": f"{ratio:.0f}",
                    }
                )

    ctx["bench"] = bench
    ctx["benchmark_overview"] = benchmark_overview(bench)
    ctx["benchmark_command"] = ".\\.venv\\Scripts\\python.exe run_benchmark_reps.py"
    if not bench:
        ctx["error"] = "Brak wynikow benchmarku. Uruchom najpierw skrypt benchmarku."

    return templates.TemplateResponse("benchmark.html", ctx)


@app.post("/he/sum", response_class=HTMLResponse)
def he_sum(
    request: Request,
    patient_id: int = Form(...),
    kind: str = Form(...),
    db: Session = Depends(get_db),
):
    ctx = common_context(request, active="/he")
    ctx["patients"] = load_patients(db)
    ctx["key_status"] = key_status()
    ctx["measurement_kinds"] = MEASUREMENT_KINDS

    rows = (
        db.query(Measurement)
        .filter(Measurement.patient_id == patient_id, Measurement.kind == kind)
        .order_by(Measurement.taken_at.desc())
        .all()
    )
    ciphertexts = [row.value for row in rows]
    if not ciphertexts:
        ctx["error"] = "Brak pomiarow dla wybranego pacjenta i typu danych."
        ctx["result_title"] = None
        return templates.TemplateResponse("he.html", ctx, status_code=400)

    try:
        result_ct = add_ciphertexts(ciphertexts)
    except Exception as exc:
        ctx["error"] = f"Nie udalo sie wykonac agregacji HE: {exc}"
        ctx["result_title"] = None
        return templates.TemplateResponse("he.html", ctx, status_code=500)

    result_plain = None
    try:
        result_plain = decrypt_number_demo(result_ct)
    except Exception:
        result_plain = None

    if result_plain is not None and not is_plausible_demo_value(kind, result_plain, len(ciphertexts), "sum"):
        ctx["demo_warning"] = (
            "Wynik demo po odszyfrowaniu wyglada na niespojny z typem pomiaru. "
            "Najczestsza przyczyna to dane zapisane innym zestawem kluczy. "
            "Wygeneruj klucze ponownie i uruchom: python seed_demo.py --reset."
        )
        result_plain = None

    ctx["result_title"] = "Suma (HE)"
    ctx["result_plain"] = result_plain
    ctx["result_ct"] = result_ct
    ctx["count"] = len(ciphertexts)
    ctx["kind"] = kind
    ctx["patient_id"] = patient_id
    return templates.TemplateResponse("he.html", ctx)


@app.post("/he/avg", response_class=HTMLResponse)
def he_avg(
    request: Request,
    patient_id: int = Form(...),
    kind: str = Form(...),
    db: Session = Depends(get_db),
):
    ctx = common_context(request, active="/he")
    ctx["patients"] = load_patients(db)
    ctx["key_status"] = key_status()
    ctx["measurement_kinds"] = MEASUREMENT_KINDS

    rows = (
        db.query(Measurement)
        .filter(Measurement.patient_id == patient_id, Measurement.kind == kind)
        .order_by(Measurement.taken_at.desc())
        .all()
    )
    ciphertexts = [row.value for row in rows]
    if not ciphertexts:
        ctx["error"] = "Brak pomiarow dla wybranego pacjenta i typu danych."
        ctx["result_title"] = None
        return templates.TemplateResponse("he.html", ctx, status_code=400)

    try:
        result_ct = add_ciphertexts(ciphertexts)
    except Exception as exc:
        ctx["error"] = f"Nie udalo sie wykonac agregacji HE: {exc}"
        ctx["result_title"] = None
        return templates.TemplateResponse("he.html", ctx, status_code=500)

    total = None
    try:
        total = decrypt_number_demo(result_ct)
    except Exception:
        total = None
    avg = (total / len(ciphertexts)) if total is not None else None

    if avg is not None and not is_plausible_demo_value(kind, avg, len(ciphertexts), "avg"):
        ctx["demo_warning"] = (
            "Wynik demo po odszyfrowaniu wyglada na niespojny z typem pomiaru. "
            "Najczestsza przyczyna to dane zapisane innym zestawem kluczy. "
            "Wygeneruj klucze ponownie i uruchom: python seed_demo.py --reset."
        )
        avg = None

    ctx["result_title"] = "Srednia (HE)"
    ctx["result_plain"] = avg
    ctx["result_ct"] = result_ct
    ctx["count"] = len(ciphertexts)
    ctx["kind"] = kind
    ctx["patient_id"] = patient_id
    return templates.TemplateResponse("he.html", ctx)
