# Lisa Pharmaceuticals

## Run the site

The account system needs the Python server; do not open the HTML files directly.
From this directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
python app.py
```

Open `http://127.0.0.1:5000`. If you open `auth.html` directly from the
folder, it forwards to the running server so registration and sign-in can work.
Accounts are stored in `instance\users.sqlite3`;
passwords are stored as salted hashes. Keep `SECRET_KEY` private and set a
persistent random value when deploying. For HTTPS deployments, set
`COOKIE_SECURE=true` and run the app behind a production WSGI server.

Checkout is served only to signed-in users through this Python application.
