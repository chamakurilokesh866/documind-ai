# Documind Flutter client

Cross-platform client for [Documind AI](https://documind-ai-h4cm.onrender.com). It talks to the same HTTP API as the web UI: streaming chat, model modes, sticky reply language, image generation with a progress placeholder, document upload, follow-up suggestions, Student Hub, Studio, and the document tools.

Supported targets:

| Target | In this repo | How you run it |
| --- | --- | --- |
| Android | yes | debug APK from CI, or `flutter run` |
| iOS | project files, no signing | needs Lokesh's Apple team |
| Web | yes | same-origin only (see below) |
| Linux | yes | `flutter run -d linux` |
| Windows | project files | `flutter run -d windows` |
| macOS | project files, no signing | needs Lokesh's Apple team |

The Python server is unchanged. Guest chat does not need an account. Chats are stored on the device.

## Requirements

- Flutter 3.50 or newer (stable), Dart 3.14
- For Android: Android SDK 35, a JDK 17
- For Linux desktop: `clang`, `cmake`, `ninja`, `pkg-config`, GTK 3 (`libgtk-3-dev`)

```bash
cd flutter_app
flutter pub get
```

## Backend URL

The default is `https://documind-ai-h4cm.onrender.com`.

Change it in the app under **Settings → Backend URL**, or at build time:

```bash
flutter run --dart-define=DOCUMIND_API_BASE=http://127.0.0.1:8000
```

Use `same-origin` on web when the Flutter build is served from the Documind host (or a reverse proxy in front of it):

```bash
flutter build web --dart-define=DOCUMIND_API_BASE=same-origin
```

### Render cold starts

The free Render service sleeps after about 15 minutes. The first request can take up to a minute and may come back as a gateway timeout. The app shows a waking banner with **Retry** instead of a blank error. Health checks wait up to 90 seconds.

### Web and CORS

The Python server does not send `Access-Control-Allow-Origin` (OPTIONS returns 405). That is intentional.

- Android, iOS, Windows, macOS and Linux call the API directly. CORS does not apply.
- A browser build can call the API only when the page and the API share an origin. Opening the web build from another host, or from `flutter run -d chrome` against the Render URL, is blocked by the browser.

To try the web UI against the live server, put a same-origin proxy in front of both the static files and `/api`.

## Run

```bash
cd flutter_app
flutter run                       # the connected phone, or the desktop default
flutter run -d chrome             # web, subject to CORS
flutter run -d linux
flutter run -d windows
flutter run -d macos
```

Phone layout uses a drawer. At 900px and wider the navigation stays in a sidebar. The composer moves with the keyboard, and the thread list is a reversed `ListView.builder` so scrolling stays cheap while answers stream.

## What the app calls

These are the routes the server actually implements. The client does not invent paths.

| Feature | Request |
| --- | --- |
| Health / languages / model list | `GET /api/health` |
| Streaming answer | `POST /api/ask/stream` (SSE: `meta`, `progress`, `delta`, `done`) |
| Non-streaming fallback | `POST /api/ask` |
| Upload PDF, text, docx, image | `POST /api/upload` (`content_base64` or `text`, plus `session_id`) |
| Image OCR, then index the text | `POST /api/ocr` then `/api/upload` |
| Add a web page | `POST /api/link` |
| Library | `GET /api/sources?session_id=` |
| Clear guest uploads | `DELETE /api/session?session_id=` |
| Feedback | `POST /api/feedback` (`rating`: `up` or `down`) |
| Export | `POST /api/export` (`markdown`, `pdf`, `share_card`) |
| Student Hub | `GET /api/student/meta`, `POST /api/student/schemes`, `/predict`, `/plan` |
| Studio | `GET /api/studio/meta`, `POST /api/studio/document`, `/api/studio/draft`, `GET /api/download/{id}` |
| X-ray, CV match, flashcards | `POST /api/xray`, `/api/cv-match`, `/api/exam` |
| Study quiz | `POST /api/study` |
| Agent team / compare | `POST /api/team`, `/api/compare` |
| Account | `POST /api/auth/signup`, `/api/auth/login`, `/api/auth/logout`, `GET /api/auth/me` |
| Memory | `GET/POST /api/memory`, `DELETE /api/memory/{id}` |

Signed-in mutations send `X-DocuMind-Request: 1` and the `documind_session` cookie. Guests work without either; the app sends the header anyway, the same way the web UI does.

Ask bodies use the fields the server validates: `question`, `model` (`auto`, `documind-1b`, `codemind-1b`, `visionmind-1b`, `researchmind-1b`, `deepseek`), `top_k`, `session_id`, `history`, `images`, `reply_language`, `privacy_mode`, `learn_consent`, optional `source` and `regenerate`.

Image prompts show a placeholder that eases toward 95% (server `progress` events can push it) and jumps to 100% when the picture arrives.

Voice input on the website uses the browser speech API when the server has no token. This client does not record audio. Scanned PDFs that need a browser rasteriser are the same: paste the text, or upload a text-based PDF.

## Android release APK

CI uploads a **debug** APK (no upload key). A release APK needs a keystore you keep private.

```bash
keytool -genkey -v -keystore upload-keystore.jks -keyalg RSA \
  -keysize 2048 -validity 10000 -alias upload
```

Create `flutter_app/android/key.properties` (do not commit it):

```
storePassword=...
keyPassword=...
keyAlias=upload
storeFile=/absolute/path/upload-keystore.jks
```

Point `android/app/build.gradle.kts` `release.signingConfig` at that keystore, then:

```bash
flutter build apk --release
flutter build appbundle --release
```

Outputs:

- `build/app/outputs/flutter-apk/app-release.apk`
- `build/app/outputs/bundle/release/app-release.aab`

`minSdk` follows the Flutter default. The manifest allows cleartext HTTP so a LAN backend works; the default server is HTTPS.

Install a debug build with:

```bash
flutter build apk --debug
adb install build/app/outputs/flutter-apk/app-debug.apk
```

## iOS and macOS

The `ios/` and `macos/` projects are in the tree. They are not signed here because that needs Lokesh's Apple Developer account. GitHub's Ubuntu runners cannot produce an App Store IPA.

### iOS (IPA)

1. Open `flutter_app/ios/Runner.xcworkspace` in Xcode on a Mac.
2. Select the **Runner** target → **Signing & Capabilities**.
3. Choose Lokesh's Team and a unique bundle id if `ai.documind.documind` is taken.
4. From `flutter_app`:

```bash
flutter build ipa --release
```

The `.ipa` is under `build/ios/ipa/`. Xcode's **Product → Archive**, then **Distribute App**, is the other path (TestFlight or Ad Hoc).

`NSAllowsArbitraryLoads` is on so a custom `http://` backend works. App Store review may ask you to narrow that to the Render host if you ship only HTTPS.

### macOS

1. Open `flutter_app/macos/Runner.xcworkspace` in Xcode.
2. Select the **Runner** target → **Signing & Capabilities** → Lokesh's Team.
3. The entitlements already allow outbound network and user-selected files (uploads).

```bash
flutter build macos --release
```

The app is `build/macos/Build/Products/Release/documind.app`. Notarize it with `notarytool` before sharing it outside the team.

## Linux, Windows, web builds

```bash
flutter build linux --release
flutter build windows --release
flutter build web --release
```

Linux bundle: `build/linux/x64/release/bundle/`.

Web output: `build/web/`. Host it on the same origin as the API, or behind a proxy that forwards `/api`.

## Checks

```bash
cd flutter_app
flutter analyze
flutter test
```

From the repo root, the Python suite is unchanged:

```bash
python3 -m unittest discover -s tests
```

## CI

`.github/workflows/flutter.yml` analyzes, runs the widget tests, and uploads:

- Android debug APK
- Web build
- Linux desktop bundle

iOS and macOS are not built in CI.
