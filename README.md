## Medical HE App

Projekt demonstracyjny do pracy dyplomowej: aplikacja do przetwarzania danych medycznych z wykorzystaniem szyfrowania homomorficznego.

## Cel projektu

Celem projektu jest pokazanie, że dane medyczne mogą być:

- zapisywane w bazie w postaci ciphertext,
- agregowane bez odsłaniania plaintextu po stronie serwera,
- przetwarzane w modelu klient-serwer z wykorzystaniem szyfrowania homomorficznego.

## Zakres aplikacji

- rejestr pacjentów,
- dodawanie pomiarów medycznych,
- automatyczne szyfrowanie danych liczbowych przed zapisem,
- przechowywanie wartości jako ciphertext `base64`,
- obliczanie sumy i średniej dla zaszyfrowanych pomiarów,
- prosty benchmark `plaintext vs HE`,
- dane demonstracyjne i smoke test.

## Stos technologiczny

- Python 3.11
- FastAPI
- SQLAlchemy
- Jinja2
- SQLite
- TenSEAL / CKKS

## Wymagania

- Python 3.11
- `pip`
- system zgodny z biblioteką `TenSEAL`

Uwaga: projekt był weryfikowany na Pythonie `3.11`. Na Pythonie `3.13` zależności nie były gotowe do uruchomienia.

## Uruchomienie

### macOS / Linux

1. Utwórz środowisko:

```bash
python3.11 -m venv .venv
```

2. Aktywuj środowisko:

```bash
source .venv/bin/activate
```

3. Zainstaluj zależności:

```bash
pip install -r requirements.txt
```

4. Wygeneruj klucze:

```bash
python client/client.py keygen
```

5. Wstaw dane demonstracyjne:

```bash
python seed_demo.py --reset
```

6. Opcjonalnie uruchom benchmark:

```bash
python run_benchmark_reps.py
```

7. Uruchom aplikację:

```bash
python -m uvicorn app.main:app --reload
```



### Windows

1. Utwórz środowisko:

```powershell
py -3.11 -m venv .venv
```

2. Aktywuj środowisko:

```powershell
.\.venv\Scripts\Activate.ps1
```

3. Zainstaluj zależności:

```powershell
pip install -r requirements.txt
```

4. Wygeneruj klucze:

```powershell
.\.venv\Scripts\python.exe client\client.py keygen
```

5. Wstaw dane demonstracyjne:

```powershell
.\.venv\Scripts\python.exe seed_demo.py --reset
```

6. Opcjonalnie uruchom benchmark:

```powershell
.\.venv\Scripts\python.exe run_benchmark_reps.py
```

7. Uruchom aplikację:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Test dymny

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

## Architektura demo a architektura docelowa

Projekt prezentuje poprawny przepływ dla operacji HE, ale aplikacja działa w trybie demonstracyjnym:

- serwer przechowuje i agreguje ciphertext,
- publiczny kontekst HE jest udostępniany backendowi,
- klucz prywatny klienta powinien pozostawać poza repozytorium,
- w aktualnym demo wpisana liczba jest szyfrowana automatycznie po stronie aplikacji,
- opcjonalne odszyfrowanie wyniku po stronie serwera służy tylko do prezentacji lokalnej.

Docelowy wariant architektury:

- szyfrowanie wejścia powinno być wykonywane po stronie klienta,
- serwer powinien operować wyłącznie na ciphertext,
- odszyfrowanie wyniku powinno odbywać się po stronie klienta.

## Klucze

- publiczny kontekst HE: `client_keys/ctx_public.bin`
- prywatny kontekst klienta:
  `~/.medical_he_client/ctx_secret.bin` na `macOS/Linux`
  `C:\Users\<user>\.medical_he_client\ctx_secret.bin` na `Windows`

Aplikacja zachowuje zgodność wsteczną ze starszym układem, ale preferowany jest zapis klucza prywatnego poza repozytorium.

## Szybki scenariusz do prezentacji

1. `py -3.11 -m venv .venv`
2. `.\.venv\Scripts\Activate.ps1`
3. `pip install -r requirements.txt`
4. `.\.venv\Scripts\python.exe client\client.py keygen`
5. `.\.venv\Scripts\python.exe seed_demo.py --reset`
6. `.\.venv\Scripts\python.exe run_benchmark_reps.py`
7. `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload`

## Wynik weryfikacji

Podczas lokalnej weryfikacji przechodziły:

- generowanie kluczy,
- seed danych demo,
- smoke test,
- benchmark,
- szyfrowanie i odszyfrowanie pojedynczej wartości,
- suma HE dla wielu ciphertextow.
