# DocuMind AI

![DocuMind AI](assets/banner.svg)

[![CI](https://github.com/chamakurilokesh866/documind-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/chamakurilokesh866/documind-ai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Licence](https://img.shields.io/badge/licence-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-brightgreen)

**Live demo:** https://documind-ai-h4cm.onrender.com (free tier — first load may take ~50s to wake)

**A bilingual (English/German), offline-first RAG system that answers questions about working-student life in Berlin — with citations, measured retrieval quality, and the honesty to abstain when the documents don't contain the answer.**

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
- **Web UI + JSON API** — a polished chat interface served by the standard library only (`python -m rag serve`), with example chips, source filter, confidence meter, citations and a retrieved-chunks debug view. No CDN, works offline.
- **Offline-first, LLM-optional** — runs fully offline with zero keys. If `OPENAI_API_KEY` is set, generation switches to any OpenAI-compatible endpoint with a citation-forcing grounded prompt, falling back to extractive answering on any error.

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
        H -- yes, API key set --> K[LLM generation<br/>grounded prompt + citations]
    end
    G --> L[Evaluation<br/>Recall@k · MRR · abstention]
    subgraph Interfaces
        M[CLI<br/>ask · eval · datasets] --> Q
        N[Web UI + JSON API<br/>python -m rag serve] --> Q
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

# Out-of-corpus questions abstain instead of guessing
python -m rag ask "What is the capital of France and when was the Eiffel Tower built?"

# Machine-readable output
python -m rag ask "What technology stack is IQ Earners built with?" --json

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
I don't have that in the documents I can search, so I won't guess. Try asking about Werkstudent rules, applications and CVs, Berlin admin (Anmeldung, tax ID, health insurance), interviews, or the products Roledost, IQ Earners and Helloooo.

[confidence: 0.25 | mode: extractive | abstained: true]
```

### Optional LLM generation

```bash
export OPENAI_API_KEY="..."            # never commit keys
export OPENAI_BASE_URL="https://api.openai.com/v1"   # any OpenAI-compatible endpoint
export OPENAI_MODEL="gpt-4o-mini"
python -m rag ask "How does Roledost review applications?"
# Force the offline extractive path even with a key set:
python -m rag ask "How does Roledost review applications?" --no-llm
```

### Web UI + JSON API

```bash
python -m rag serve --port 8000
# open http://127.0.0.1:8000
```

Chat interface (stdlib `http.server`, embedded HTML/CSS/JS, no external
assets): EN/DE example-question chips, source filter (corpus + datasets),
top-k selector, confidence meter, mode badge (extractive / LLM /
abstained), expandable sources with dataset row numbers, and a
retrieved-chunks debug toggle showing scores and matched terms. All
document/user text is rendered via `textContent` (XSS-safe).

| Endpoint | Description |
| --- | --- |
| `GET /` | Chat web UI |
| `GET /api/health` | `{status, documents, chunks, sources}` |
| `GET /api/sources` | Every corpus/dataset source with kind + chunk count |
| `POST /api/ask` | Body `{question, top_k, source}` → `{answer, citations, confidence, abstained, mode, chunks}` |

```bash
curl -s localhost:8000/api/health
curl -s -X POST localhost:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question": "Wie mache ich die Anmeldng beim Buergeramt?", "top_k": 5}'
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
docker run --rm documind-ai ask "Was ist die Anmeldung in Berlin?"
docker run --rm documind-ai eval
docker run --rm -p 8000:8000 documind-ai serve --host 0.0.0.0 --port 8000
```

## Evaluation

`data/eval/questions.json` contains 34 labelled questions: 30 answerable (English and German, including typo questions, dataset questions and source-filter questions) with the expected source, and 4 out-of-corpus questions that must trigger abstention. `python -m rag eval` runs every question through the real retrieval + answering path over corpus + datasets together.

Measured on the shipped data (7 corpus documents + 4 datasets, 168 chunks):

| Metric | Result |
| --- | --- |
| Recall@1 | **1.000** |
| Recall@3 | **1.000** |
| MRR | **1.000** |
| Abstention accuracy (4 out-of-corpus) | **1.000** |
| False abstentions | **0** |

Honest caveat: this is a small, author-labelled evaluation set over a small demo corpus + synthetic sample datasets, so perfect scores show the pipeline is correct and well-tuned for this data — not that retrieval is solved in general, and not "100% accuracy" on arbitrary real-world questions. The value is the harness: add documents, datasets and questions, and the same command tells you immediately whether quality holds. See [docs/ACCURACY.md](docs/ACCURACY.md) for how confidence, abstention, fuzzy matching and boosts work, and where the limits are.

## Corpus

Sample/demo documents in `data/corpus/` (general guidance, not legal advice):

| Document | Covers |
| --- | --- |
| `werkstudent-basics.md` | 20h/week in semester, full-time in breaks, enrolment requirement |
| `applications-and-cv.md` | German Lebenslauf format, ATS keywords, Anschreiben |
| `berlin-admin.md` | Anmeldung, tax ID (Steueridentifikationsnummer), health insurance |
| `interviews.md` | Vorstellungsgespräch preparation and follow-up |
| `roledost.md` | Roledost — done-for-you job applications (roledost.app) |
| `iq-earners.md` | IQ Earners — AI-assisted quiz/mock-exam platform (iqearners.online) |
| `helloooo.md` | Helloooo — anonymous 1:1 video/text chat (helloooo.site) |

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
│   ├── answer.py      # confidence, abstention, cited extractive/LLM answers
│   ├── evaluate.py    # Recall@k, MRR, abstention metrics
│   ├── web.py         # stdlib web UI + JSON API (python -m rag serve)
│   └── cli.py         # ask / ingest / eval / datasets / serve
├── data/
│   ├── corpus/        # 7 sample documents (EN/DE terminology)
│   ├── datasets/      # 4 synthetic sample datasets (CSV/JSONL/JSON)
│   └── eval/          # 34 labelled evaluation questions
├── docs/ACCURACY.md   # confidence, abstention, fuzzy matching, limits
├── tests/             # 45 unit tests (unittest, stdlib only)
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
- [x] Web UI + JSON API with the same abstention/citation contract (stdlib)
- [x] Multi-dataset ingestion (CSV/JSONL/JSON) with row-level citations
- [x] Source filtering in CLI, API and UI
- [ ] Corpus hot-reload and per-document metadata filters (language, topic)

## Author

**Lokesh Chamakuri** — M.Sc. Data Science student in Berlin (University of Europe for Applied Sciences), builder of [Roledost](https://roledost.app), [IQ Earners](https://iqearners.online) and [Helloooo](https://helloooo.site).

- LinkedIn: [linkedin.com/in/lokeshchamakuri](https://www.linkedin.com/in/lokeshchamakuri)
- GitHub: [github.com/chamakurilokesh866](https://github.com/chamakurilokesh866)

## Licence

MIT — see [LICENSE](LICENSE).
