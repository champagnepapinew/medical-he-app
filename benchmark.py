import base64
import csv
import random
import time

import tenseal as ts

from app.he_server import add_ciphertexts
from project_paths import BENCHMARK_RESULTS_PATH, resolve_secret_context_path


SECRET_PATH = resolve_secret_context_path()
if not SECRET_PATH.exists():
    raise RuntimeError("Brak kontekstu prywatnego - uruchom najpierw: python client/client.py keygen")

_SECRET_CTX = ts.context_from(SECRET_PATH.read_bytes())


def encrypt_fast(ctx, value: float) -> str:
    vec = ts.ckks_vector(ctx, [float(value)])
    return base64.b64encode(vec.serialize()).decode("utf-8")


def decrypt_fast(ctx, ciphertext_b64: str) -> float:
    raw = base64.b64decode(ciphertext_b64.encode("utf-8"))
    vec = ts.ckks_vector_from(ctx, raw)
    return float(vec.decrypt()[0])


def run_once(n: int, seed: int = 42) -> dict[str, float | int | None]:
    random.seed(seed)
    values = [random.uniform(1, 100) for _ in range(n)]

    t0 = time.perf_counter()
    plain_sum = sum(values)
    t_plain = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    ciphertexts = [encrypt_fast(_SECRET_CTX, value) for value in values]
    t_enc = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    result_ct = add_ciphertexts(ciphertexts)
    t_he = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    dec = decrypt_fast(_SECRET_CTX, result_ct)
    t_dec = (time.perf_counter() - t0) * 1000.0

    err = abs(plain_sum - dec) if dec is not None else None

    return {
        "n": n,
        "t_plain_ms": t_plain,
        "t_enc_ms": t_enc,
        "t_he_ms": t_he,
        "t_dec_ms": t_dec,
        "plain_sum": plain_sum,
        "dec_sum": dec,
        "error": err,
    }


def main() -> None:
    ns = [10, 100, 500]
    results = []
    keys = ["n", "t_plain_ms", "t_enc_ms", "t_he_ms", "t_dec_ms", "plain_sum", "dec_sum", "error"]

    for n in ns:
        print(f"Uruchamianie benchmarku dla n={n}...")
        result = run_once(n, seed=12345)
        results.append(result)
        print(result)

    with BENCHMARK_RESULTS_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for result in results:
            writer.writerow({key: result.get(key) for key in keys})

    print(f"Wyniki zapisane do {BENCHMARK_RESULTS_PATH.name}")


if __name__ == "__main__":
    main()
