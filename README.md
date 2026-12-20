# Business Card Generator

**Create Your Professional Digital Business Card** — a premium dark navy/gold
Flask web app that designs, generates and downloads print-ready business cards
with a scannable QR vCard.

Built by **Shiboshree Roy** · Qodora Software Solution Service Ltd., Dhaka, Bangladesh.

![UI screenshot](docs/ui-screenshot.png)
![Sample card](docs/sample-card.png)

## Features

- **Live preview** — the card updates as you type (name, title, company,
  phone/WhatsApp, email, website, address, LinkedIn/GitHub/X/Facebook, tagline).
- **Color themes** — Gold, Black, Blue, Purple, Green, plus a custom color picker.
- **Layout styles** — Classic (photo left), Centered, Minimal (no photo).
  Preview and generated file always match.
- **Photo & logo upload** — PNG/JPG/WEBP up to 5 MB, validated and center-cropped
  into a circle; an initials avatar is used automatically when no photo is uploaded.
- **Print-ready output** — server-side Pillow rendering at **1050 × 600 px,
  300 DPI** (standard 3.5 × 2 in card), downloadable as **PNG and PDF**.
- **QR vCard** — every card carries a QR code encoding name, title, company,
  phone, email, website and address; scanning it saves the contact.
- **Recent Cards** — generated cards are stored in SQLite with thumbnail, name,
  title and date/time. View All, re-download PNG/PDF, click **Load** to refill
  the form, or delete. Persists across restarts.
- **Safe by default** — CSRF token on forms, upload type/size validation,
  path-traversal-safe downloads, no debug mode, secret key from `SECRET_KEY`
  env var (random per run otherwise).

## Run on Windows (easiest)

1. Install **Python 3.10+** from https://www.python.org/downloads/
   (tick **"Add python.exe to PATH"**).
2. Unzip this project and double-click **`run.bat`**.
   It creates a virtual environment, installs dependencies, starts the server
   and opens http://127.0.0.1:5000 in your browser.
3. Keep the black window open while using the app; press `Ctrl+C` to stop.

## Run manually (Windows / macOS / Linux)

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 — set `PORT` env var to use another port.

## Tech stack

- **Flask 3** (Python) — routes, CSRF, SQLite recent-cards store
- **Pillow** — 1050×600 card rendering, photo crop, PDF export
- **qrcode** — QR vCard generation
- **HTML5 / CSS3 / vanilla JS** — premium responsive UI, live preview
- Bundled **DejaVu** fonts so cards render identically on Windows and Linux

## Folder structure

```
business-card-generator/
├── app.py                  # Flask routes, validation, recent-cards DB
├── render.py               # Pillow card renderer (themes/layouts/QR)
├── requirements.txt
├── run.bat                 # Windows one-click start
├── templates/index.html    # UI page
├── static/
│   ├── css/style.css
│   ├── js/app.js           # live preview + generate/download/recent
│   ├── uploads/            # uploaded photos/logos (auto-created)
│   └── generated/          # generated PNG/PDF cards
├── assets/fonts/           # bundled DejaVu fonts
├── tests/test_app.py       # 18 automated tests
└── docs/                   # screenshots
```

## Tests

```bash
pip install pytest
python -m pytest tests/ -q
```

Covers routes, PNG dimensions/DPI, PDF output, all themes/layouts, photo
upload, validation + CSRF errors, recent-cards save/list/load/delete and
path-traversal protection.

## Honest limits

- Local single-user app: no accounts, no cloud sync. Recent cards and uploads
  live on the machine running the server.
- PDF is a print-ready single-card page (3.5 × 2 in at 300 DPI), not a
  press sheet with bleed/crop marks — add bleed at the print shop if needed.
- The QR code encodes a vCard; very long field values make a denser QR.
- For public hosting, put it behind a real WSGI server (gunicorn/waitress)
  and set a fixed `SECRET_KEY` environment variable.

## License

MIT © 2026 Shiboshree Roy. Bundled DejaVu fonts under the DejaVu Fonts License.
