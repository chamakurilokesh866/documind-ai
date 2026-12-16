# DocuMind AI v16: core features

All five features live in rag/core_features/ and are wired into rag/web.py
through three hooks (handle_get, handle_post, handle_delete) plus
rate_bucket(). The UI code is /static/features.js and /static/features.css
(rag/core_features/assets.py); app.js only exposes window.DocuMind and calls
optional window.DocuMindHooks.

| Feature | Endpoint(s) | With keys | Without keys |
|---|---|---|---|
| Voice in | POST /api/voice/transcribe | Whisper (openai/whisper-large-v3-turbo) on HF Inference, with a language hint for te/hi/ta/kn/ml/bn/mr/gu/pa/ur/en | Browser Web Speech API (Chrome/Edge), using the chosen Indian language |
| Voice out | POST /api/voice/speak | Optional MMS-TTS when DOCUMIND_SERVER_TTS=1 and no browser voice exists (CC-BY-NC weights, off by default) | Browser speechSynthesis with xx-IN voices. Answers are read aloud automatically after a spoken question |
| OCR | POST /api/ocr | HF vision model (DOCUMIND_OCR_MODEL, default Qwen/Qwen2.5-VL-7B-Instruct), then OCR.space (OCR_SPACE_API_KEY) | tesseract.js in the browser with eng plus the selected Indic pack (tel, tam, kan, mal, ben, mar, guj, pan, ori, urd) |
| History + share | GET /api/history, POST /api/history/save, POST /api/history/rename, DELETE /api/history/{id}, POST /api/share, GET /api/share/{id}, GET /share/{id} | Supabase tables from supabase/migrations/20261216_core_features.sql | Chats in localStorage; share links in SQLite (DOCUMIND_FEATURES_DB, default data/documind_features.db, not persistent on Render) |
| Web link | POST /api/link (or paste a URL in the message box) | Same | Same (no key needed). SSRF-safe fetch: public IPs only, pinned connection, ports 80/443, 4 redirects, 2 MB (5 MB PDF), 12 s |
| Study mode | POST /api/study | LLM fallback chain writes MCQs, answer key, explanations and flashcards as JSON | Deterministic cloze MCQs and flashcards from the source sentences |

GET /api/features/status reports which engine each feature uses.

Env vars (all optional): HF_TOKEN (with the "Make calls to Inference
Providers" permission), DOCUMIND_STT_MODEL, DOCUMIND_OCR_MODEL,
OCR_SPACE_API_KEY, DOCUMIND_SERVER_TTS, SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY, DOCUMIND_FEATURES_DB.

Editing the UI: the sources are features.js, features.css, share.html
and share.js. Regenerate assets.py with a build script, or edit the strings
in rag/core_features/assets.py directly.
