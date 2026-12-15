# DocuMind AI

![DocuMind AI](assets/banner.svg)

[![CI](https://github.com/chamakurilokesh866/documind-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/chamakurilokesh866/documind-ai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Licence](https://img.shields.io/badge/licence-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-brightgreen)

**Live demo:** https://documind-ai-h4cm.onrender.com (free tier — first load may take ~50s to wake)

**A bilingual (English/German) document & world-knowledge assistant: ask about geography, science, history, technology, health, environment, languages, Berlin/Germany life, jobs and careers — or upload your own CV/PDF and get grounded guidance. Document answers cite their sources and abstain instead of guessing; general questions get clearly labelled AI answers.**

Built from scratch in pure Python (standard library only): no API keys, no vector database, no third-party packages needed to run, test or evaluate it.

## Why this project

Most RAG demos hide the interesting engineering behind a framework and an API key. This one implements the core retrieval stack by hand and proves it works:

- **Hybrid retrieval, from scratch** — Okapi BM25 and TF-IDF cosine similarity, implemented with `math` only, fused with Reciprocal Rank Fusion (RRF) plus a heading-match boost.
- **Bilingual EN/DE queries** — umlaut folding (ä→ae, ß→ss) and synonym expansion (*Werkstudent ↔ working student, Gehalt ↔ salary, Bewerbung ↔ application, Krankenversicherung ↔ health insurance, Anmeldung ↔ registration*, …), so a German question retrieves English documents and vice versa.
- **Grounded answers with citations** — extractive answers composed only from retrieved sentences, with inline citations like `[1]` mapped to source documents and headings.
- **Abstention** — a confidence score (query-term coverage incl. synonyms + retrieval strength) gates answering; below threshold the system says it doesn't have the answer instead of hallucinating.
- **Measured, not claimed** — a labelled evaluation set (30 answerable EN/DE questions incl. typos and dataset questions + 4 out-of-corpus) reporting Recall@1, Recall@3, MRR and abstention accuracy. See [Evaluation](#evaluation).
- **Typo-tolerant** — fuzzy matching (Damerau-Levenshtein distance ≤ 1 + prefix) so *werkstudnet*, *anmeldng* and *lebensluaf* still retrieve the right documents, plus exact-phrase, heading, definition-intent and structured-record boosts.
- **Multi-dataset ingestion** — drop `.csv`, `.jsonl` or `.json` datasets into `data/datasets/`; every row becomes a citable chunk with dataset + row metadata, indexed together with the corpus. See [Datasets](#datasets).
- **ChatGPT-like web app** — dark glass UI with sidebar, streaming answers (SSE), multi-turn history, markdown rendering, copy/regenerate, follow-up chips, new chat, conversation saved in your browser, and a retrieved-chunks debug view. Served by the standard library only (`python -m rag serve`).
- **Upload your CV / PDF / documents** — drag & drop PDF, DOCX, TXT, MD, CSV or JSON (max 10 MB); text is extracted with pure-stdlib parsers (PDF FlateDecode/Tj/TJ/ToUnicode, DOCX zip+XML), chunked and indexed per session in memory only. CV quick actions: summarise, list skills, improve for Werkstudent roles, match against a pasted job description.
- **OCR for scans & images** — scanned PDFs and images are OCRed *in your browser* with Tesseract.js (English + German, lazy-loaded from CDN only when needed; pdf.js renders scanned pages). Only the extracted text is uploaded.
- **Server-configured AI** — the operator sets `NVIDIA_API_KEY` (or `OPENAI_API_KEY`) as a server environment variable, e.g. in the Render dashboard. No API key is ever asked for or stored in the browser, and client-supplied keys are ignored. No server key = extractive, offline-capable answers.
- **Image retrieval** — visual questions (or the Images toggle) fetch relevant thumbnails from Wikimedia Commons / Openverse in parallel with attribution + licence links. Images are retrieved, never generated, and a failed lookup never blocks the text answer.
- **World knowledge corpus** — 14 built-in documents (geography, science & space, history, technology & AI, health, environment, languages, Berlin/Germany life, jobs, money & taxes, Werkstudent/CV/interviews) plus 5 sample datasets: 321 chunks total.

## What's new in v4 — intent routing, working AI, reference UI

- **It understands the message first** (`rag/router.py`) — every message is
  classified before retrieval: greeting / thanks / help (friendly chat reply
  with suggestion chips, **never** an abstention — typing "hi" no longer
  returns "Abstained, confidence 0%"), image request, CV/document question,
  follow-up, or general question, in English or German.
- **Automatic source routing** — Sources default to **Auto**: Berlin questions
  search Berlin/Werkstudent docs first, science questions the science doc, CV
  questions your uploads first, and so on. Answers show a
  `Used: World geography · …` chip. If the routed subset cannot answer
  confidently, the search automatically widens to the full corpus, so routing
  never hides an answer. A manual source filter remains in Settings.
- **General questions use AI, labelled** — when the documents do not cover a
  question and server AI is configured, Documind-1B answers from general
  knowledge labelled **"AI general answer — not from documents"** (no fake
  citations). Explicit document/CV questions ("in my document…") still abstain
  honestly, and "summarise my CV" with nothing uploaded prompts for the
  upload instead of matching unrelated corpus text.
- **AI actually working — fallback + diagnostics** — previously the LLM was
  only called after successful retrieval (greetings/out-of-corpus questions
  abstained without trying AI) and a wrong `NVIDIA_MODEL` id failed silently
  into extractive mode. Now: model-not-found (404, or a 400 naming the model)
  retries the next known-good NVIDIA instruct model
  (`meta/llama-3.1-8b-instruct` → `meta/llama-3.3-70b-instruct` →
  `nvidia/llama-3.1-nemotron-70b-instruct`), the working model is cached in
  memory, and failures surface as safe categories only:
  `GET /api/health` → `features.ai_status`, `features.last_ai_error`
  (`auth` / `model_not_found` / `rate_limited` / `timeout` / `network` / …),
  `features.last_ai_error_detail` (`{"category", "http_status"}` — never the
  provider body or key), `features.ai_model`; answers carry `mode`
  (`ai` | `extractive` | `chat` | `general-ai`), `ai_error`,
  `ai_error_detail`, `route`,
  `sources_used` and `label`. The key is still server-env only, never logged
  or echoed. Streaming works on every path (chat, grounded AI, general AI),
  with an immediate SSE `meta` event carrying the route.
- **v4.1 provider hardening** — live v4 still showed
  `last_ai_error: "provider_error"` with a valid NVIDIA model id, so the
  request itself was made maximally compatible: payload is exactly
  `{model, messages, temperature, max_tokens, stream}` (a non-model HTTP 400
  retries once ultra-minimal `{model, messages}`), explicit
  `Accept: application/json` + `User-Agent: DocuMind-AI/4.1` headers (some
  gateways reject urllib's default agent), and base-URL normalisation so
  `NVIDIA_BASE_URL` works with or without `/v1`, with a trailing slash, or as
  the full `.../v1/chat/completions` endpoint. `provider_error` (5xx) and
  `bad_request` (400) now also advance through the fallback model chain
  (previously only `model_not_found` did); auth/rate-limit/timeout still stop
  immediately. Streaming shares the same retry/fallback logic.
- **Reference-design UI** — dark charcoal/purple theme: sidebar with logo,
  chat **Search** (⌘S), **New Chat** (⌘N), history with active highlight,
  **View All History**, **Prompt Templates** (CV summary, job match, explain
  simply, German translation, interview prep), **Discover** topic cards
  (Geography, Science, History, Berlin life, Careers, Money), **Settings**
  (language EN/DE, images toggle, sources Auto/manual, clear chats/uploads)
  and a profile footer. Purple user bubbles, grey assistant bubbles with
  copy / like / dislike (stored in your browser), route/sources chip,
  confidence meter only on document answers, Regenerate, follow-up and
  suggestion chips, credited image gallery. Composer has the purple
  **Documind-1B** model pill, settings gear, attach menu and the disclaimer
  "Documind-1B can make mistakes. Document answers cite sources; check
  important info." Mobile-collapsible, XSS-safe (`textContent` only), no
  API-key input anywhere.
- **Fast responses** — in-memory index (corpus is never re-read per request),
  response cache for deterministic answers (chat/extractive), image lookup in
  parallel with a short bounded wait that never blocks the text answer,
  gzip HTML, streaming first token (meta event immediately).

## What's new in v3 — Documind-1B

- **ChatGPT-style redesign** — sidebar with chat history and your documents,
  model selector in the top bar (**Documind-1B** active; **Documind-2B** and
  **Documind-3B** shown as *Coming soon*), "How can I help?" suggestion cards,
  attach menu (CV/PDF/DOCX, image OCR, paste job description), labelled
  Images/Sources/EN-DE controls, mobile-collapsible sidebar. Every option has
  a visible label and helper text.
- **Documind-1B model** — a trained retrieval + calibration artefact
  (`data/model/documind-1b.json`, built by `python -m rag train` from the
  corpus, QA datasets and evaluation set: learned term/expansion weights and
  a calibrated abstention threshold). Honest naming: this is **not** a
  1B-parameter neural model — it is our retrieval + server-AI engine. The
  ready-to-run package to fine-tune a real ~1B open base model and name it
  Documind-1B is in [`training/`](training/README.md) (Kaggle free-GPU QLoRA
  notebook, SQuAD/Dolly/GermanQuAD/CV datasets); once hosted, the server uses
  it via `LLM_BASE_URL` / `LLM_MODEL=documind-1b` env vars.
- **Kaggle datasets** — SQuAD-format JSON ingestion built in; registry with
  Kaggle slugs, licences and download steps in
  [`docs/DATASETS.md`](docs/DATASETS.md). Sample QA set:
  `data/datasets/world_qa.jsonl`.
- **Security hardening** — CSP + hardening headers on every response,
  per-IP rate limits, body-size caps, upload magic-byte validation,
  DOCX zip-bomb guard, filename sanitisation, session isolation/TTL,
  same-origin-only CORS, prompt-injection guard (uploaded text is treated as
  untrusted data in the AI prompt), generic errors, no key logging/echo.
  The API key still comes **only** from server environment variables
  (Render dashboard) — never asked for in the browser.
- **Model API** — `POST /api/ask` accepts `"model": "documind-1b"`;
  `documind-2b`/`documind-3b` return a friendly `400 model_coming_soon`.
  `/api/health` reports `features.model: "Documind-1B"`.


## Architecture

```mermaid
flowchart LR
    subgraph Ingestion
        A[data/corpus/*.md] --> B[Heading-aware parsing]
        B --> C[Sentence chunking<br/>with overlap + stable IDs]
    end
    subgraph Retrieval
        C --> D[BM25 index]
        C --> E[TF-IDF index]
        Q[Question EN/DE] --> F[Umlaut folding +<br/>synonym expansion]
        F --> D
        F --> E
        D --> G[Reciprocal Rank Fusion<br/>+ heading boost]
        E --> G
    end
    subgraph Answering
        G --> H{Confidence<br/>above threshold?}
        H -- no --> I[Abstain:<br/>not in the documents]
        H -- yes --> J[Extractive answer<br/>with citations]
        H -- yes, server AI key set --> K[LLM generation<br/>grounded prompt + citations]
    end
    G --> L[Evaluation<br/>Recall@k · MRR · abstention]
    subgraph Interfaces
        M[CLI<br/>ask · eval · datasets] --> Q
        N[Web app + JSON/SSE API<br/>python -m rag serve] --> Q
        U[Upload CV/PDF · browser OCR] --> C
        IM[Wikimedia/Openverse images] --> N
    end
    DS[data/datasets/*.csv · *.jsonl · *.json<br/>row-level chunks + citations] --> C
```

## Quickstart

Requires Python 3.11+. Nothing to install.

```bash
git clone https://github.com/chamakurilokesh866/documind-ai.git
cd documind-ai

# Corpus statistics
python -m rag ingest

# Ask in English
python -m rag ask "How many hours per week can a Werkstudent work during the semester?"

# Ask in German (same corpus, bilingual retrieval)
python -m rag ask "Wie viele Stunden pro Woche darf ein Werkstudent in der Vorlesungszeit arbeiten?"

# Typos are fine (fuzzy matching), datasets are searchable, sources filterable
python -m rag ask "How many hours can a werkstudnet work per week?"
python -m rag ask "What does Bewerbung mean in English?"
python -m rag ask "What does Bewerbung mean?" --source german_work_vocab.csv

# List every corpus + dataset source with record/chunk counts
python -m rag datasets

# World knowledge
python -m rag ask "What is the capital of France and when was the Eiffel Tower built?"

# Out-of-corpus questions abstain instead of guessing
python -m rag ask "What are tomorrow's winning lottery numbers?"

# Machine-readable output
python -m rag ask "How does the human heart pump blood?" --json

# Run the evaluation and the test suite
python -m rag eval
python -m unittest discover -s tests -v
```

### Real example output

```text
$ python -m rag ask "How many hours per week can a Werkstudent work during the semester?"
During the lecture period (Vorlesungszeit), a Werkstudent typically works up to 20 hours per week. [1] Many students work 16 to 20 hours per week in term time and increase their hours in the breaks. [1] In the semester breaks (Semesterferien), working full-time is commonly possible because there are no lectures to attend. [1]

Sources:
[1] werkstudent-basics.md — Working hours in semester and semester breaks

[confidence: 0.96 | mode: extractive | abstained: false]
```

```text
$ python -m rag ask "What does Bewerbung mean in English?"
term: Bewerbung. english: application. category: application. example_sentence: Ich sende meine Bewerbung heute ab.. [1]

Sources:
[1] german_work_vocab.csv — Bewerbung (row 1)

[confidence: 0.65 | mode: extractive | abstained: false]
```

```text
$ python -m rag ask "What is the capital of France and when was the Eiffel Tower built?"
The Eiffel Tower is a famous iron lattice tower in Paris, France, that was completed in 1889. [1] France is a country in Western Europe with Paris as its capital city. [1]

Sources:
[1] world-geography.md — Europe and Germany

[confidence: 0.81 | mode: extractive | abstained: false]
```

```text
$ python -m rag ask "What are tomorrow's winning lottery numbers?"
I don't have that in the documents I can search, so I won't guess. Try asking about the world (geography, science, history, technology, health, environment, languages), Berlin and Germany life, Werkstudent rules, applications and CVs — or upload your own document and ask about it.

[confidence: 0.29 | mode: extractive | abstained: true]
```

### Optional LLM generation

```bash
export NVIDIA_API_KEY=nvapi-...   # server-side only, never in the browser
export NVIDIA_BASE_URL="https://integrate.api.nvidia.com/v1"
export NVIDIA_MODEL="meta/llama-3.1-8b-instruct"
# Or OpenAI instead: OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL
python -m rag ask "How does machine learning work?"
# Force the offline extractive path even with a key set:
python -m rag ask "How does machine learning work?" --no-llm
```

### Web UI + JSON API

```bash
python -m rag serve --port 8000
# open http://127.0.0.1:8000
```

Dark glass chat app (stdlib `http.server`, embedded HTML/CSS/JS in
`rag/ui.py`): sidebar with upload zone, CV guidance actions, a
server-AI status line and built-in sources; streaming answers with typing
indicator; markdown rendering (safe subset, built with `textContent`
— never `innerHTML`); confidence meter; mode badge (Extractive / AI /
Abstained); expandable citations; image gallery with attribution;
copy/regenerate/follow-up chips; multi-turn history persisted in
`localStorage`; source filter, top-k selector and retrieved-chunks
debug toggle. The core UI needs no external assets; Tesseract.js and
pdf.js load lazily from a CDN only for OCR. Repeated questions are
served from a small in-memory response cache and the HTML is gzipped.

### Upload, OCR and CV guidance

Drag & drop (or browse/paste) a CV or any document: PDF, DOCX, TXT,
MD, CSV, JSON, JSONL up to 10 MB. PDF text extraction is pure stdlib
(FlateDecode streams, `Tj`/`TJ` operators, literal/hex strings,
ToUnicode CMaps); DOCX is read via `zipfile` + XML. Uploaded chunks
join a per-session retriever (base corpus + your documents) kept
**only in server memory** with a ~2-hour TTL and size caps — nothing
is written to disk, and sessions cannot see each other's documents.
Citations name your uploaded filename. After uploading a CV, quick
actions summarise it, list its skills, suggest Werkstudent
improvements, or match it against a pasted job description (gaps
included). These work extractively and get fluent when the server AI key is configured.

Scanned PDFs (no extractable text) and images return a `needs_ocr`
flag; the browser then runs Tesseract.js OCR (eng+deu, with progress)
— pdf.js renders scanned pages to canvas first (first 5 pages) — and
uploads only the extracted text. If the CDN/OCR is unavailable, the UI
says so and suggests pasting text instead. OCR quality depends on
image quality; it is not perfect.

### AI key (server-side, Render env vars)

The AI key is configured **only on the server** — the browser never
asks for, sends or stores a key, and any `llm`/`api_key` fields sent
by a client are ignored. On Render: open the `documind-ai` service →
**Environment** → add:

| Variable | Value |
| --- | --- |
| `NVIDIA_API_KEY` | your NVIDIA API key (secret, dashboard only) |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` (default, optional) |
| `NVIDIA_MODEL` | `meta/llama-3.1-8b-instruct` (default, optional) |

`render.yaml` already declares these (`NVIDIA_API_KEY` with
`sync: false`, so Render prompts the owner and the value never lands
in git). Save, let the service redeploy, and the sidebar switches to
**AI: server-configured**; answers stream from the model with the
same grounded citation prompt. `GET /api/health` reports only
`features.ai_configured: true/false` — never the key.

Alternatives: `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL`,
or generic `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` for any
OpenAI-compatible endpoint. Precedence: NVIDIA → OpenAI → generic.
Base URLs must be `https://` (`http://` only for localhost). If the
provider fails, the answer falls back to extractive and says so.
Without any server key the app is fully extractive and works offline
except for OCR/image lookup.

### Image retrieval

Visual questions ("Show me pictures of Berlin", capitals, planets,
animals…) or the Images toggle fetch thumbnails from Wikimedia
Commons, topped up from Openverse — free, no key, ~3s bounded wait, in
parallel so text is never blocked. Every image shows title,
creator/attribution, licence and a source link. Images are retrieved
from those collections, not generated, and relevance is whatever the
source search returns.

| Endpoint | Description |
| --- | --- |
| `GET /` | Chat web app (gzipped) |
| `GET /api/health` | `{status, documents, chunks, sources, features}` |
| `GET /api/sources?session_id=` | Corpus/dataset sources + your session uploads |
| `POST /api/ask` | `{question, top_k, source, session_id, history, images}` → answer, citations, confidence, mode, chunks, images (client `llm`/`api_key` fields are ignored) |
| `POST /api/ask/stream` | Same body → SSE `meta` / `delta` / `done` events |
| `POST /api/upload` | `{session_id, filename, content_base64}` or `{session_id, filename, text}` → indexed document or `{needs_ocr: true}` |
| `DELETE /api/session?session_id=` | Clear your uploads from server memory |

```bash
curl -s localhost:8000/api/health
curl -s -X POST localhost:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question": "Wie mache ich die Anmeldng beim Buergeramt?", "top_k": 5}'
curl -s -N -X POST localhost:8000/api/ask/stream -H 'Content-Type: application/json' \
  -d '{"question": "What is the capital of France?"}'
```

Invalid input returns a JSON `400` error (no stack traces); unknown
routes return `404`.

### Optional Streamlit UI

```bash
pip install -r requirements-optional.txt
streamlit run streamlit_app.py
```

### Docker

```bash
docker build -t documind-ai .
docker run --rm -p 8000:8000 documind-ai   # web app on http://127.0.0.1:8000
```

## Evaluation

`data/eval/questions.json` contains 39 labelled questions: 35 answerable (English and German, including typo, dataset, world-knowledge and source-filter questions) with the expected source, and 4 out-of-corpus questions that must trigger abstention. `python -m rag eval` runs every question through the real retrieval + answering path over corpus + datasets together.

Measured on the shipped data (14 corpus documents + 5 datasets, 321 chunks, Documind-1B artefact applied):

| Metric | Result |
| --- | --- |
| Recall@1 | **1.000** |
| Recall@3 | **1.000** |
| MRR | **1.000** |
| Abstention accuracy (4 out-of-corpus) | **1.000** |
| False abstentions | **0** |

Honest caveat: this is a small, author-labelled evaluation set over a small demo corpus + synthetic sample datasets, so near-perfect scores show the pipeline is correct and well-tuned for this data — not that retrieval is solved in general, and not "100% accuracy" on arbitrary real-world questions. The value is the harness: add documents, datasets and questions, and the same command tells you immediately whether quality holds. See [docs/ACCURACY.md](docs/ACCURACY.md) for how confidence, abstention, fuzzy matching and boosts work, and where the limits are.

## Corpus

Sample/demo documents in `data/corpus/` (general guidance, not legal advice):

| Document | Covers |
| --- | --- |
| `world-geography.md` | Continents, oceans, countries/capitals, rivers, mountains |
| `science-and-space.md` | Solar system, gravity, atoms, biology/chemistry basics |
| `history-highlights.md` | Civilizations, printing press, world wars, Berlin Wall |
| `technology-and-ai.md` | Computers, internet, programming, ML, LLMs, RAG, security |
| `health-and-body.md` | Heart, brain, nutrition, sleep, exercise (general info) |
| `environment-and-climate.md` | Greenhouse effect, renewables, recycling/Pfand |
| `languages-of-the-world.md` | Language families, German grammar, CEFR, learning tips |
| `berlin-and-germany-life.md` | Transport, housing, study, healthcare, everyday life |
| `jobs-and-careers.md` | Data/software careers, contracts, salary, networking |
| `money-and-taxes-germany.md` | Lohnsteuer, Steuerklassen, Sozialversicherung, banking |
| `werkstudent-basics.md` | 20h/week in semester, full-time in breaks, enrolment |
| `applications-and-cv.md` | German Lebenslauf format, ATS keywords, Anschreiben |
| `berlin-admin.md` | Anmeldung, tax ID, health insurance, semester ticket |
| `interviews.md` | Vorstellungsgespräch preparation and follow-up |

Product-specific documents from an earlier version live in
`data/optional/` and are **not** loaded by default.

Drop your own `.md`, `.txt` or `.json` files into `data/corpus/` and re-run — ingestion, chunking and indexing are automatic.

## Datasets

The system is built to use lots of datasets, not just documents. Corpus
documents and dataset rows are indexed together by default; citations
name the exact dataset file and row. Curated corpus documents get a
small ranking prior over supplementary dataset rows, so a near-duplicate
FAQ row cannot outrank the document it summarises — while dataset-only
answers (vocabulary, job skills, CV keywords) still rank first.

Included sample datasets in `data/datasets/` — **all synthetic/sample
data written for this project** (no scraped or copyrighted data, no
real company postings, no invented statistics):

| Dataset | Rows | Format | Contents |
| --- | ---: | --- | --- |
| `werkstudent_faq.jsonl` | 28 | JSONL Q&A | EN/DE Werkstudent, application and Berlin-admin FAQ |
| `german_work_vocab.csv` | 56 | CSV | German work vocabulary: german, english, category, example |
| `job_skills_dataset.csv` | 42 | CSV | Synthetic sample postings: role, generic company type, skills, German level, hours |
| `cv_keywords.json` | 6 | JSON mapping | Role → CV keywords (data analyst, software, working student, ML, BI) |

```bash
python -m rag datasets   # every source with record/chunk counts
```

### Add your own dataset

Drop a file into `data/datasets/` and restart — no code changes:

- **CSV** — one row per record, rendered column-aware:
  `term: Bewerbung. english: application. category: application.`
- **JSONL** — one object per line; `question`/`answer`, `title`/`text`,
  `term`/`definition` and generic key/value shapes are recognised.
- **JSON** — an array of objects, or a mapping such as role → keywords.

```jsonl
{"question": "What is a Werkstudent?", "answer": "An enrolled student working part-time."}
{"term": "Gehalt", "definition": "salary"}
```

```csv
german,english,category,example_sentence
Bewerbung,application,application,Ich sende meine Bewerbung heute ab.
```

Note: `.md`/`.txt` files placed in `data/datasets/` are indexed as
documents too, so keep dataset documentation outside that folder.

### Scaling to large/external datasets

Export Kaggle / Hugging Face / internal data to CSV or JSONL with the
shapes above and drop the files in — ingestion, chunking, indexing,
citations, source filtering and evaluation work unchanged. The sparse
BM25+TF-IDF index is in-memory and comfortable for thousands of rows;
for hundreds of thousands of chunks, the documented scaling path is
dense embeddings + a vector store (Chroma/pgvector/Qdrant) behind the
same `search(query, top_k, source)` interface, re-benchmarked on this
eval harness. No external dataset is bundled or claimed here.

## Project structure

```text
documind-ai/
├── rag/
│   ├── text.py        # umlaut folding, tokenisation, EN/DE synonym expansion
│   ├── ingest.py      # document loading, heading parsing, sentence chunking
│   ├── retrieval.py   # BM25 + TF-IDF, RRF, heading/phrase/definition boosts
│   ├── router.py      # intent classification + automatic source routing (v4)
│   ├── answer.py      # confidence, abstention, cited/AI/general/chat answers, AI fallback + diagnostics
│   ├── uploads.py     # PDF/DOCX extraction, per-session in-memory index
│   ├── images.py      # Wikimedia Commons / Openverse image retrieval
│   ├── evaluate.py    # Recall@k, MRR, abstention metrics
│   ├── ui.py          # embedded chat app (streaming, OCR, AI status)
│   ├── web.py         # stdlib web app + JSON/SSE API (python -m rag serve)
│   └── cli.py         # ask / ingest / eval / datasets / serve
├── data/
│   ├── corpus/        # 14 world/Berlin documents (EN/DE terminology)
│   ├── optional/      # product docs, not loaded by default
│   ├── datasets/      # 4 synthetic sample datasets (CSV/JSONL/JSON)
│   └── eval/          # 39 labelled evaluation questions
├── docs/ACCURACY.md   # confidence, abstention, fuzzy matching, limits
├── tests/             # 130 unit tests (unittest, stdlib only)
├── assets/banner.svg
├── streamlit_app.py   # optional demo UI
├── Dockerfile
└── .github/workflows/ci.yml   # Python 3.11 + 3.12: tests, eval, CLI smoke tests
```

## Design decisions and trade-offs

**Why BM25 + TF-IDF with RRF instead of embeddings-only?**
For a small, terminology-heavy corpus (exact terms like *Anmeldung*, *Immatrikulationsbescheinigung*, product names, URLs), sparse lexical retrieval is precise, deterministic, explainable and free to run. BM25 handles term saturation and document length; TF-IDF cosine adds a different ranking signal; RRF fuses them without score calibration. Every result can show *why* it ranked (matched terms, both scores, both ranks) — something embedding-only demos rarely expose.

**Why extractive answering by default?**
It cannot hallucinate: every sentence is copied from a retrieved chunk and cited. The trade-off is fluency — answers read like quoted evidence, not prose. The optional LLM mode trades that guarantee for fluency while keeping the same retrieval, citations and abstention gate.

**Why abstention as a first-class feature?**
A RAG system that always answers will eventually invent. The confidence gate (original-term coverage, synonym-aware effective coverage, TF-IDF strength) makes "I don't know" a measured behaviour, evaluated on out-of-corpus questions — not an afterthought.

**Scaling path (future work, deliberately not faked here):**
swap or augment the sparse index with dense embeddings (sentence-transformers) and a vector store (Chroma, pgvector, Qdrant), add a cross-encoder reranker, and grow the evaluation set with real user questions. The retriever interface (`search(query, top_k) -> list[SearchResult]`) is the seam where that plugs in without touching answering or evaluation.

## Roadmap

- [ ] Dense retrieval option (sentence-transformers + Chroma/pgvector) behind the same interface, benchmarked against the sparse baseline on this eval harness
- [ ] Cross-encoder reranking of the fused top-k
- [ ] Larger, independently labelled evaluation set (including hard negatives)
- [x] Web app + JSON/SSE API with the same abstention/citation contract (stdlib)
- [x] Multi-dataset ingestion (CSV/JSONL/JSON) with row-level citations
- [x] Source filtering in CLI, API and UI
- [x] CV/PDF/DOCX upload with per-session indexing + browser OCR
- [x] Server-configured AI key via Render env vars (NVIDIA/OpenAI/generic) with streaming — never asked in the browser
- [x] Image retrieval from Wikimedia Commons / Openverse with attribution
- [x] World-knowledge corpus (14 documents) with honest eval metrics
- [ ] Corpus hot-reload and per-document metadata filters (language, topic)

## Author

**Lokesh Chamakuri** — M.Sc. Data Science student in Berlin (University of Europe for Applied Sciences), builder of [Roledost](https://roledost.app), [IQ Earners](https://iqearners.online) and [Helloooo](https://helloooo.site).

- LinkedIn: [linkedin.com/in/lokeshchamakuri](https://www.linkedin.com/in/lokeshchamakuri)
- GitHub: [github.com/chamakurilokesh866](https://github.com/chamakurilokesh866)

## Licence

MIT — see [LICENSE](LICENSE).
