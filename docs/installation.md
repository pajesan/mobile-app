# Windows installation and deployment

Install Python, Git, PostgreSQL, Flutter, and the Android SDK. The SDK should include platform tools and a platform supported by Flutter's generated Android project. Add Git, Flutter, and PostgreSQL's bin directory to your PowerShell PATH.

From the project folder:

```powershell
py -m venv .venv
$python = (Resolve-Path ./.venv/Scripts/python.exe).Path
& $python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
& $python -c "from secrets import token_urlsafe; print(token_urlsafe(64))"
```

Put the generated secret in .env. Choose a database password, set POSTGRES_PASSWORD in .env, and use that password when prompted below:

```powershell
psql -U postgres -h 127.0.0.1 -c "CREATE ROLE campus LOGIN CREATEDB"
psql -U postgres -h 127.0.0.1 -c '\password campus'
psql -U postgres -h 127.0.0.1 -c "CREATE DATABASE campus OWNER campus"
```

CREATEDB allows the local developer account to create the test database. Docker users can initialize an alternative development database with `docker compose up -d db` after configuring .env.

```powershell
& $python backend/manage.py makemigrations --check --dry-run
& $python backend/manage.py migrate
& $python backend/manage.py createsuperuser
& $python backend/manage.py seed_demo --password 'Capstone-demo-71!'
& $python backend/manage.py test campus
& $python backend/manage.py runserver 0.0.0.0:8000
```

Open http://127.0.0.1:8000/ for administration and http://127.0.0.1:8000/api/docs/ for Swagger.

## Android development

In another PowerShell terminal:

```powershell
Set-Location mobile
flutter doctor -v
flutter doctor --android-licenses
flutter pub get
flutter analyze
flutter test
flutter emulators
flutter emulators --launch YOUR_AVD_ID
flutter devices
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/
```

## Chrome development

Start the Django server first, then open a second PowerShell terminal in the
repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-web.ps1
```

The Chrome app uses `http://127.0.0.1:8000/api/`. The Django development CORS
policy accepts local Chrome origins. Set `CORS_ALLOWED_ORIGINS` to exact HTTPS
origins before production deployment.

For a physical phone, enable developer options and USB debugging, connect by USB, approve the device prompt, and run:

```powershell
adb devices
adb reverse tcp:8000 tcp:8000
flutter devices
flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000/api/
```

For a shared Wi-Fi connection use `ipconfig` to find the PC's IPv4 address. Add that address to DJANGO_ALLOWED_HOSTS, allow inbound TCP 8000 for the private network, and pass its URL as API_BASE_URL.

## Deployment and release

Set DJANGO_DEBUG=0, configure a strong secret, set allowed hosts and the HTTPS origin, and provide PostgreSQL credentials via the server environment. Give the production application its own database and persistent private media directory. Run migrations and collect static files as part of release. Back up PostgreSQL and private media together.

```powershell
& $python backend/manage.py migrate
& $python backend/manage.py collectstatic --noinput
& $python backend/manage.py check --deploy
Set-Location backend
& ../.venv/Scripts/waitress-serve.exe --listen=127.0.0.1:8000 config.wsgi:application
```

Serve the application behind an HTTPS reverse proxy. Set DJANGO_TRUST_PROXY=1 when the proxy overwrites X-Forwarded-Proto and is the only route to Waitress. Set DJANGO_CSRF_ORIGINS to the deployed HTTPS origin. Leave evidence files outside publicly served directories.

Use a private Android release keystore for distribution. Open a new PowerShell terminal at the repository root. If you need a new keystore, generate it from the mobile project directory:

```powershell
Set-Location mobile
New-Item -ItemType Directory -Path keys -Force
keytool -genkeypair -v -keystore keys/campus-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias campus
Copy-Item android/key.properties.example android/key.properties
```

Enter the keystore passwords in android/key.properties. Build and install the APK from the mobile project directory:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://maintenance.example.edu/api/
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

- [PostgreSQL Windows downloads](https://www.postgresql.org/download/windows/)
- [Flutter installation](https://docs.flutter.dev/install/manual)
- [Flutter Android release and signing](https://docs.flutter.dev/deployment/android)

## Run the prepared workspace

This workspace has an ignored local environment file, virtual environment, portable PostgreSQL instance, and workspace-local SDKs. Start Django with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-local.ps1
```

Open http://127.0.0.1:8000/ and sign in as `demo_manager`. The Android demo usernames are `demo_student` and `demo_technician`. All three seeded fictional accounts use the development password set in the seed command above.

When an emulator is running, launch the local development build in another terminal:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-android.ps1
```

For release signing, copy mobile/android/key.properties.example to mobile/android/key.properties and fill in your own keystore path and passwords. Without that file the Android release configuration uses the local debug key for build verification.
