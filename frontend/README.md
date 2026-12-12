# BusPlus frontend

Statikus frontend (HTML + CSS + natív ES modulok, build lépés nélkül).

| Fájl | Szerep |
|---|---|
| `index.html`, `styles.css`, `app.js`, `lib/` | a felület |
| `Dockerfile`, `nginx.conf.template` | éles kiszolgálás: nginx (nem root), a `/api/*` kéréseket az API-hoz proxyzza (`API_UPSTREAM`) |
| `dev_server.py` | helyi fejlesztői szerver SPA-fallbackkel (http://127.0.0.1:5173) |

Az API címe (`lib/config.js`): a :5173-as fejlesztői szerverről `http://127.0.0.1:8000`, minden más
esetben (compose, Kubernetes) ugyanarról az originről `/api`. Így nincs CORS, és nincs környezetenként
eltérő build.
