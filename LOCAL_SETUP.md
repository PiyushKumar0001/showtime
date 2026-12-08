# Run and host Showtime

Start with **1** on Windows or **2** in WSL. **3–5** cover PyCharm, your first ticket, and Gmail. **6** covers the original project, **7** transfers your database, and **8** deploys to a server. The ZIP contains source code and sample artwork. Your database is created on your machine.

## 1. Windows 11 with PowerShell or Command Prompt

Use 64-bit Python 3.12, 3.13, or 3.14. The setup script checks the Windows launcher and then the Python on your PATH. Extract the ZIP. Open the folder that contains `manage.py`, click the Explorer address bar, type `powershell`, and press Enter.

```powershell
.\setup.bat
.\run_server.bat
```

The setup script creates `.venv`, installs packages, copies the environment template on first use, initializes SQLite, and adds screenings. Once the server starts, open [Showtime locally](http://127.0.0.1:8000/). Press **Ctrl+C** in that terminal to stop it. On subsequent days, run `.\run_server.bat`. Refresh the sample dates with `.\.venv\Scripts\python.exe manage.py seed_showtime`.

If setup cannot find a compatible interpreter, run `py -0p` to list your Windows installations. If none are compatible, run `winget install --id Python.Python.3.13 --exact`, reopen your terminal in the project folder, and rerun setup.

If you prefer individual PowerShell steps, run these from that same folder. The example below uses 3.13. Change the launcher version to match your installation. Using the interpreter directly also works when PowerShell’s activation policy is restricted.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_showtime
.\.venv\Scripts\python.exe manage.py runserver
```

For later examples beginning with `python manage.py`, use `.\.venv\Scripts\python.exe manage.py` on Windows.

## 2. WSL Ubuntu

These commands target Ubuntu 24.04 with Python 3.12. Keep the project in the Linux filesystem for smoother development. In the unzip command, replace the quoted path with the actual location of the downloaded ZIP. A Windows D: drive appears at `/mnt/d`.

```bash
sudo apt update
sudo apt install python3.12 python3.12-venv unzip
mkdir -p ~/projects
unzip "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/Showtime.zip" -d ~/projects
cd ~/projects/Showtime
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_showtime
python manage.py runserver
```

Open [the app](http://127.0.0.1:8000/) in your Windows browser. For another terminal, run `cd ~/projects/Showtime` and `source .venv/bin/activate` again. Each platform needs its own virtual environment.

## 3. Open the project in PyCharm

1. Choose **File → Open** and select the folder containing `manage.py`. For WSL, browse to the Linux project through `\\wsl.localhost\Ubuntu\home\YOUR_LINUX_USER\projects\Showtime`. Substitute your distro name from `wsl -l -q`.
2. In **Settings → Python Interpreter**, select the existing project environment. On Windows this is `.venv\Scripts\python.exe`. With a WSL interpreter, select your distro and `/home/YOUR_LINUX_USER/projects/Showtime/.venv/bin/python`.
3. Run `python manage.py runserver` in the activated project terminal. A regular Python Run Configuration works too. Choose `manage.py` as the script, `runserver` as the parameter, and the project folder as the working directory.
4. If your PyCharm edition cannot add a WSL interpreter, open the source folder in the editor and run Django from the WSL terminal in section 2.

## 4. Make your first booking and open admin

1. Open the app while signed out. Select **Create an account**, enter a username, an email, and a password, then submit. Use an address you control for Gmail delivery.
2. Choose a film, a screening, and one to eight seats. The summary updates the amount in rupees. Click **Send booking code**.
3. For the default `EMAIL_MODE=file`, open a second terminal in the same environment and run:

   ```bash
   python manage.py preview_mail
   ```

   Enter the six-digit code into the browser within ten minutes. With Gmail enabled, read the code from your inbox. Only the most recent code on that booking works. A new seat selection supersedes your earlier pending request. Another customer can confirm a seat while you are entering the code.
4. Choose **Confirm & issue tickets**. Use **Download tickets** or open **My bookings**. In local preview, the full email, including its PDF attachment, is in `.local-mail/`. Running `preview_mail` again shows the ticket email and attachment name. For a real inbox, follow section 5.
5. To administer Showtime, run:

   ```bash
   python manage.py createsuperuser
   ```

   Enter your own admin username, email, and password. Log in with this account, then use **Account menu → Admin panel**, or visit [local admin](http://127.0.0.1:8000/admin/). Regular signup creates a customer account.
6. To programme a real screening, create the **Movie** and **Theater**, add a **Screen**, add its physical seats through the screen’s inline seat table, then add a **Show** with date, time, and price. Screen capacity records the intended layout size. The seat map uses the individual seat records. “Reserved” on a physical seat closes it across screenings. Confirmed bookings occupy seats on one screening only. Give additional staff only the Django model permissions they need.

## 5. Send from your personal Gmail

1. In your own Google Account, enable **2-Step Verification**. Open **App passwords** and create one for Showtime. Availability depends on account type and security settings. Keep the generated password in your local configuration. [Google’s app password instructions](https://support.google.com/accounts/answer/185833)
2. Open `.env` beside `manage.py` and set:

   ```dotenv
   EMAIL_MODE=gmail
   GMAIL_ADDRESS=your.address@gmail.com
   GMAIL_APP_PASSWORD=your_generated_app_password
   ```

3. Save and restart Django. Showtime sends as **Showtime <your.address@gmail.com>** over Gmail SMTP on port 587 with STARTTLS. Book a new screening using an email address you can inspect. Check that the first email contains the code and the second contains the PDF.
4. If a code email fails, check the sender settings, restart, and request a new code after one minute. If ticket delivery fails after confirmation, use **Download tickets** immediately or **Email my tickets** after the cooldown. Existing bookings keep the email address used to request their code.
5. To switch back locally, set `EMAIL_MODE=file` and restart. The actual `.env`, generated emails, SQLite database, and uploaded media are excluded from Git.

## 6. Bring data from your original Show project

For a clean demo, use the default setup. To upgrade your old records, work from a **copy** in a separate project directory. The original initial Django migration is included.

- Stop the old app, back up its database and media, and keep the backup private. If the old app actually ran against MySQL, its live records are in that MySQL database. The SQLite file in the old ZIP is a separate database.
- For an old SQLite database, put its copy at `legacy.sqlite3` in the new project. In `.env` set `DB_ENGINE=sqlite` and `SQLITE_PATH=legacy.sqlite3`. Run `python manage.py migrate`. This keeps existing users and rebuilds per-show seat claims from confirmed bookings. If two historical bookings claim the same seat for one show, reconcile those bookings in the copy before retrying.
- Copy the corresponding **movie posters** into `media/movie_posters/` with their existing relative filenames. Review legacy uploads before serving them publicly. Use Django admin to replace personal or unrelated files with actual posters. Current branding and demo artwork are bundled separately.
- Log in with an existing account, inspect the catalogue and bookings, and add an email under **Account menu → Ticket email** if needed. Run `seed_showtime` to add the fictional programme alongside existing films. Keep the same strong signing key when moving an already deployed Showtime instance so its sessions and pending OTPs continue to validate.

## 7. Transfer all Showtime data from SQLite to MySQL

Use this procedure from WSL or Ubuntu. The built-in command copies every Django-managed application table, including users and password hashes, permissions, groups, sessions, admin history, all movie and booking records, and join tables. It copies primary keys and compares every field of every row. Django creates its own migration history when initializing the new schema. Uploaded image bytes live under `media/` and need a filesystem backup or copy.

### A. Stop writes and back up

Stop `runserver` with **Ctrl+C**, or stop the production service with `sudo systemctl stop showtime`. Keep other app instances and background writers stopped until verification finishes. Run the following in the active project environment with `DB_ENGINE=sqlite`. Use a new backup directory for each transfer.

```bash
umask 077
backup_dir="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup_dir"
export SHOWTIME_BACKUP_DIR="$backup_dir"
python manage.py shell -c 'import os, sqlite3; from pathlib import Path; from django.conf import settings; src=sqlite3.connect(settings.DATABASES["default"]["NAME"]); dst=sqlite3.connect(Path(os.environ["SHOWTIME_BACKUP_DIR"])/"showtime.sqlite3"); src.backup(dst); dst.close(); src.close()'
python manage.py shell -c 'import os, shutil; from pathlib import Path; from django.conf import settings; src=Path(settings.MEDIA_ROOT); dest=Path(os.environ["SHOWTIME_BACKUP_DIR"])/"media"; shutil.copytree(src,dest) if src.exists() else dest.mkdir()'
cp .env "$backup_dir/settings.env"
```

Store the backup privately, including an off-machine copy. It contains account records and your local secrets.

### B. Create a fresh MySQL database

Use MySQL 8.0.11+ with InnoDB and Python’s native driver. On Ubuntu 24.04 with local MySQL:

```bash
sudo apt install mysql-server default-libmysqlclient-dev build-essential pkg-config python3-dev
sudo service mysql start
python -m pip install "mysqlclient>=2.2.1,<3"
sudo mysql
```

At the MySQL prompt, choose a new unused database name and replace the example password with a strong private password. These commands assume TCP localhost. Use the host and account permitted by your managed provider if different.

```sql
CREATE DATABASE showtime_import CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER 'showtime_app'@'127.0.0.1' IDENTIFIED BY 'replace-with-a-private-password';
GRANT ALL PRIVILEGES ON showtime_import.* TO 'showtime_app'@'127.0.0.1';
EXIT;
```

On native Windows, install MySQL Server and the same Python driver in your Windows environment. Run the SQL in MySQL Workbench as a database administrator. Keep Django and its driver in the same Python environment.

### C. Initialize, copy, and verify

Keep the source selected in `.env` while setting the destination:

```dotenv
DB_ENGINE=sqlite
MYSQL_DATABASE=showtime_import
MYSQL_USER=showtime_app
MYSQL_PASSWORD='replace-with-your-private-password'
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
```

```bash
python manage.py migrate --database=default
python manage.py migrate --database=mysql_target
python manage.py copy_to_mysql
python manage.py copy_to_mysql --verify-only
```

Use a newly created destination with no sample films, users, or edits to its permission catalogue. The copy replaces only Django’s freshly generated content types and permissions to preserve source IDs. It rejects existing business data. InnoDB rolls the transfer back if a write or comparison fails. The final output should read **All application records and relationships match.**

### D. Switch the application

Change only `DB_ENGINE=mysql` in `.env`. Keep the MySQL credentials and the existing `DJANGO_SECRET_KEY`. If you are moving machines, copy the saved poster directory to the configured `SHOWTIME_MEDIA_ROOT`. Run:

```bash
python manage.py check
python manage.py showmigrations
python manage.py runserver
```

On a hosted installation, start the service instead. Sign in with an existing user, inspect an old booking, download its PDF, open admin, and view an uploaded poster. Before accepting new bookings, confirm that the expected users and previous data are present. To roll back during the maintenance window, restore `DB_ENGINE=sqlite` and the original `SQLITE_PATH`, then restart. Once new writes are accepted in MySQL, reconcile them before rolling back.

## 8. Host on an Ubuntu server

This example uses Ubuntu 24.04, a domain you control, Nginx, Gunicorn, and a single server with persistent disk. Replace `cinema.example.com` with your actual domain throughout. Point its DNS A record at the server’s public IPv4 address. Configure an AAAA record only if your server handles IPv6. Allow inbound HTTP/HTTPS and your administrative SSH access. Allow outbound SMTP on port 587 for Gmail.

### A. Install and place the app

Upload `Showtime.zip` to your SSH user’s home directory, then connect to the server.

```bash
sudo apt update
sudo apt install python3.12 python3.12-venv nginx unzip certbot python3-certbot-nginx
sudo useradd --system --user-group --home-dir /var/lib/showtime --shell /usr/sbin/nologin showtime
sudo install -d -m 0755 /srv/showtime
sudo install -d -o showtime -g showtime -m 0750 /var/lib/showtime
sudo install -d -o showtime -g showtime -m 0755 /srv/showtime/media
sudo unzip "$HOME/Showtime.zip" -d /srv/showtime
sudo mv /srv/showtime/Showtime /srv/showtime/app
cd /srv/showtime/app
sudo python3.12 -m venv .venv
sudo .venv/bin/python -m pip install -r requirements.txt
sudo install -o root -g showtime -m 0640 .env.example .env
sudoedit .env
```

For the initial install, use a fresh app directory. Keep the app code and virtual environment readable by the service. Keep the database under `/var/lib/showtime` and uploaded posters under `/srv/showtime/media` so replacing source files does not remove them.

### B. Configure production

Generate a secret with `python3 -c "import secrets; print(secrets.token_urlsafe(64))"`. Save it privately and use the same value across restarts. Configure the actual values in `.env`:

```dotenv
DJANGO_DEBUG=0
DJANGO_SECRET_KEY='paste-your-generated-secret-here'
DJANGO_ALLOWED_HOSTS=cinema.example.com
DJANGO_TRUSTED_ORIGINS=https://cinema.example.com
DB_ENGINE=sqlite
SQLITE_PATH=/var/lib/showtime/db.sqlite3
SHOWTIME_MEDIA_ROOT=/srv/showtime/media
EMAIL_MODE=gmail
GMAIL_ADDRESS=your.address@gmail.com
GMAIL_APP_PASSWORD=your_google_app_password
```

Then initialize the database, create an admin, and collect assets. For your existing data, restore a verified database backup to the configured location first and give the service account ownership of the SQLite file. Restore corresponding reviewed posters to the media directory. Skip the sample programme if you are entering your own real screenings.

```bash
sudo -u showtime .venv/bin/python manage.py migrate
sudo -u showtime .venv/bin/python manage.py createsuperuser
sudo -u showtime .venv/bin/python manage.py seed_showtime
sudo .venv/bin/python manage.py collectstatic --noinput
sudo -u showtime .venv/bin/python manage.py check --deploy
```

Review the deployment check output for your domain. The included settings use HTTPS redirects, secure cookies, and a one-day HSTS policy. Extending HSTS to every subdomain or preloading a domain requires control of those subdomains.

### C. Run Gunicorn and configure Nginx

```bash
sudo install -m 0644 deploy/showtime.service /etc/systemd/system/showtime.service
sudo systemctl daemon-reload
sudo systemctl enable --now showtime
sudo systemctl status showtime --no-pager
sudo install -m 0644 deploy/showtime.nginx /etc/nginx/sites-available/showtime
sudoedit /etc/nginx/sites-available/showtime
```

In the Nginx file, change `server_name cinema.example.com;` to your real domain. Gunicorn binds to loopback. Nginx serves the static artwork and public poster uploads, passes HTTPS status to Django, and limits repeated POST requests.

```bash
sudo ln -s /etc/nginx/sites-available/showtime /etc/nginx/sites-enabled/showtime
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d cinema.example.com
sudo certbot renew --dry-run
```

Run the link command once. Choose HTTPS redirection if Certbot asks. Open your real HTTPS address, create a customer account, request a code, complete a booking, open the PDF attachment, and sign in separately as staff. Django’s development server is only used locally. [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [Gunicorn deployment](https://gunicorn.org/deploy/) · [Certbot](https://certbot.eff.org/instructions?ws=nginx&os=snap)

### D. Operating the installation

- **Logs** — `sudo journalctl -u showtime -n 100 --no-pager` and `sudo tail -n 100 /var/log/nginx/error.log`.
- **Updates** — Stop the service, back up the data, deploy the new source, install its dependencies, apply migrations, collect static files, run checks, and restart. Preserve `.env`, the database, and media.
- **Backups** — Save the database, media, and private environment settings together. Test restoration on a separate machine. With MySQL, use the provider’s database backup or a consistent InnoDB dump.
- **Sample dates** — Run `sudo -u showtime /srv/showtime/app/.venv/bin/python /srv/showtime/app/manage.py seed_showtime` to extend the demo schedule. For live cinema listings, manage showtimes in admin.
- **Database choice** — SQLite works on one persistent host. For greater concurrent write traffic or multiple app instances, perform the MySQL transfer before scaling. All app instances also need access to the same uploaded media.

## Troubleshooting

| Symptom | Check |
|---|---|
| No films or screenings | Run `python manage.py seed_showtime` against the selected database. Only future screenings appear. |
| Code missing in local mode | Run `python manage.py preview_mail` from the same environment. Local preview writes files even when you enter a real email. |
| Gmail rejects sign-in | Verify 2-Step Verification, app password availability, sender address, and port 587 connectivity. Restart after editing `.env`. |
| Code rejected or seats taken | Use the latest code for that booking. Request a fresh code after expiry, or choose available seats again if someone confirmed first. |
| No admin link | Sign in as an active staff user. Set staff permissions through a superuser account. |
| Missing table or database | Run `python manage.py showmigrations` and `python manage.py migrate` with the intended database selected. |
| Poster missing after moving | Check the stored relative filename, the media folder, Nginx alias, and file read permissions. |
| 400, CSRF errors, or HTTPS loop | Compare the actual domain with the allowed hosts and HTTPS trusted origin. Check Nginx’s forwarded protocol and the TLS certificate. |
| Service returns 502 | Check systemd logs, Gmail settings, secret length, database permissions, virtual environment, and the matching loopback port. |
| MySQL connection refused | Check the MySQL service, database name, account host, password, port, and driver in the active virtual environment. |

Reference details for Django’s database support are in the [Django database guide](https://docs.djangoproject.com/en/5.2/ref/databases/).
