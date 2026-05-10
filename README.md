# BusPlus

Bus menetrend + késésjelentő alkalmazás FastAPI backenddel és egyszerű statikus frontenddel.

## Követelmények

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) telepítve

## 1) Függőségek telepítése

A projekt gyökerében:

```bash
uv sync
```

## 2) Backend indítása

A projekt gyökerében:

```bash
source .venv/bin/activate
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend URL-ek:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

Megjegyzés:

- Ha a `uv run fastapi dev` nálad lassú vagy néha elakad, a fenti `uvicorn` indítás megbízhatóbb.

## 3) Frontend indítása

Új terminálban:

```bash
cd frontend
python3 dev_server.py
```

Frontend URL:

- http://127.0.0.1:5173
