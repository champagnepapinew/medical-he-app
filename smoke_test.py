import os
import re
import tempfile

_temp_db_dir = tempfile.TemporaryDirectory(prefix="medical-he-smoke-")
os.environ["MEDICAL_HE_DB_PATH"] = os.path.join(_temp_db_dir.name, "app.db")

from fastapi.testclient import TestClient

from app.db.database import Base, SessionLocal, engine
from app.db.models import Patient
from app.main import app
from client.client import decrypt


def assert_ok(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200, f"{path} zwróciło {response.status_code}"


def extract_ciphertext(html: str) -> str:
    match = re.search(r"<textarea[^>]*readonly>([^<]+)</textarea>", html)
    assert match is not None
    return match.group(1).strip()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    client = TestClient(app)

    for path in ["/", "/patients", "/measurements", "/he", "/benchmark"]:
        assert_ok(client, path)

    patient_response = client.post(
        "/patients",
        data={"name": "Test Pacjent", "note": "Test dymny"},
        follow_redirects=False,
    )
    assert patient_response.status_code == 303

    db = SessionLocal()
    try:
        patient_id = db.query(Patient).order_by(Patient.id.desc()).first().id
    finally:
        db.close()

    bad_measurement = client.post(
        "/measurements",
        data={"patient_id": patient_id, "kind": "glucose", "value": "błędna-liczba", "taken_at": ""},
    )
    assert bad_measurement.status_code == 400

    good_measurement = client.post(
        "/measurements",
        data={"patient_id": patient_id, "kind": "glucose", "value": "98.5", "taken_at": ""},
        follow_redirects=False,
    )
    assert good_measurement.status_code == 303

    second_measurement = client.post(
        "/measurements",
        data={"patient_id": patient_id, "kind": "glucose", "value": "101.5", "taken_at": ""},
        follow_redirects=False,
    )
    assert second_measurement.status_code == 303

    sum_response = client.post(
        "/he/sum",
        data={"patient_id": patient_id, "kind": "glucose"},
    )
    assert sum_response.status_code == 200

    avg_response = client.post(
        "/he/avg",
        data={"patient_id": patient_id, "kind": "glucose"},
    )
    assert avg_response.status_code == 200

    sum_ciphertext = extract_ciphertext(sum_response.text)
    avg_ciphertext = extract_ciphertext(avg_response.text)

    assert abs(decrypt(sum_ciphertext) - 200.0) < 0.5
    assert abs(decrypt(avg_ciphertext) - 100.0) < 0.5

    print("Test dymny OK")


if __name__ == "__main__":
    try:
        main()
    finally:
        _temp_db_dir.cleanup()
