# Flask REST API

A REST API for video metadata.

## Local setup

Use Python 3.11 or later. In PowerShell, run the following from the project directory.

```powershell
python -m venv flask-rest-api
.\flask-rest-api\Scripts\python.exe -m pip install -r requirements.txt
.\flask-rest-api\Scripts\python.exe -m flask --app main init-db
$env:VIDEO_API_TOKEN = .\flask-rest-api\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
.\flask-rest-api\Scripts\python.exe main.py
```

The database initialization command preserves existing data in `database.db`.

## API access

`GET /video/<id>` is public. `PUT`, `PATCH`, and `DELETE` require an
`Authorization: Bearer <token>` header whose token matches `VIDEO_API_TOKEN`.
If the environment variable is unset, writes return HTTP 401. Treat the token
as an administrator credential. For deployments, supply it through your secret
store and send it only over HTTPS.

Send `name`, `views`, and `likes` in a JSON object or form body. `PUT` requires
all three fields. `PATCH` changes only the supplied fields. Names must contain
1 to 100 characters and counters must be nonnegative 64-bit integers.

## Credits

Source code was written with the guidance from [Tech With Tim](https://youtu.be/xqJXDZvtogY).
