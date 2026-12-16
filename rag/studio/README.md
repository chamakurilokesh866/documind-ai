# DocuMind document studio (v16)

Turns chat prompts into downloadable documents and drafts emails and messages. It's pure-Python stdlib with no pip installs.

## Endpoints
- `GET  /api/studio/meta`: templates, formats, draft kinds, tones, languages, and whether PDF Indic shaping is on
- `POST /api/studio/intent` `{text}`: returns `{kind: "document"|"draft"|null, ...}` (deterministic fallback when no LLM)
- `POST /api/studio/document` `{prompt, template?, format?, language?, text?, document_id?, use_uploads?, doc?}`: returns files with `/api/download/<id>` URLs and a preview
- `POST /api/studio/draft` `{prompt, kind?, tone?, language?, variant?}`: returns subject, body, and mailto/WhatsApp/SMS/LinkedIn links. **Never sends anything.**
- `GET  /api/download/<id>`: the file with the correct MIME type and filename; `?inline=1` for PDF/HTML. Returns 404 `file_expired` after the TTL.

## Formats and templates
- **Formats:** PDF, DOCX, PPTX, XLSX, CSV, Markdown, HTML.
- **Templates:** resume/CV, cover letter, report, formal letter, Indian government letter, GST invoice, meeting minutes, project proposal, assignment, notes.

## Environment variables
- `STUDIO_FILE_TTL_SECONDS`: how long generated files are kept (default 3600)
- `STUDIO_MAX_FILES`: maximum number of files kept (default 600)
- `STUDIO_MAX_BYTES`: total size cap for kept files

## Indic text
The `fonts/` folder bundles Noto Sans fonts (SIL OFL 1.1, see `fonts/OFL.txt`) for Latin/₹, Devanagari, Telugu, Tamil, Kannada, Malayalam, Bengali, Gujarati, Gurmukhi and Oriya. They are subset-embedded in PDFs with ToUnicode, so text stays copyable.

Full conjunct shaping in PDF needs the optional `uharfbuzz` package. Without it, the PDF uses a basic matra reorder: readable, but not perfect. DOCX, PPTX and HTML (Print / Save as PDF) always shape correctly, because the viewer does the shaping. Urdu/Arabic are not supported in PDF.
