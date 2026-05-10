# BusPlus frontend

Statikus frontend a BusPlus alkalmazáshoz.

## Fájlok

- `index.html` - main UI
- `styles.css` - stílusok
- `app.js` - kliens logika
- `dev_server.py` - egyszerű helyi dev szerver SPA fallbackkel

## Indítás

```bash
cd frontend
python3 dev_server.py
```

Frontend: http://127.0.0.1:5173

## Backend kapcsolat

- A frontend alapból a `http://127.0.0.1:8000` API-t hívja.
- Login/register a backend auth endpointokra megy (`/register`, `/login`).
