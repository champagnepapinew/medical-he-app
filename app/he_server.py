import base64

import tenseal as ts

from project_paths import PUBLIC_CTX_PATH


_CTX: ts.Context | None = None


def load_public_context() -> ts.Context:
    global _CTX
    if _CTX is not None:
        return _CTX

    if not PUBLIC_CTX_PATH.exists():
        raise RuntimeError(
            "Brak pliku client_keys/ctx_public.bin. "
            "Najpierw uruchom: python client/client.py keygen"
        )

    _CTX = ts.context_from(PUBLIC_CTX_PATH.read_bytes())
    return _CTX


def _load_vec(ctx: ts.Context, ciphertext_b64: str) -> ts.CKKSVector:
    raw = base64.b64decode(ciphertext_b64.encode("utf-8"))
    return ts.ckks_vector_from(ctx, raw)


def add_ciphertexts(ciphertexts_b64: list[str]) -> str:
    if not ciphertexts_b64:
        raise ValueError("Brak danych do agregacji.")

    ctx = load_public_context()
    acc = _load_vec(ctx, ciphertexts_b64[0])
    for b64 in ciphertexts_b64[1:]:
        acc += _load_vec(ctx, b64)

    return base64.b64encode(acc.serialize()).decode("utf-8")


def average_ciphertexts(ciphertexts_b64: list[str]) -> str:
    if not ciphertexts_b64:
        raise ValueError("Brak danych do agregacji.")

    ctx = load_public_context()
    acc = _load_vec(ctx, ciphertexts_b64[0])
    for b64 in ciphertexts_b64[1:]:
        acc += _load_vec(ctx, b64)

    acc *= 1.0 / len(ciphertexts_b64)
    return base64.b64encode(acc.serialize()).decode("utf-8")
