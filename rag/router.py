"""Intent understanding + automatic source routing (v4).

Every message is classified before retrieval so the assistant behaves
like a chat product instead of a search box:

- ``greeting`` / ``thanks`` / ``help``  -> friendly chat reply, never
  an abstention, no citations needed.
- ``image``      -> explicit picture request; image retrieval fires
  automatically and the subject is extracted for the image search.
- ``cv``         -> CV / job-match guidance; routed to the user's
  uploads first, then CV/career knowledge.
- ``document``   -> question about the built-in corpus or an uploaded
  document; grounded, cited, abstains when evidence is missing.
- ``general``    -> decided after retrieval: when the documents do
  not cover a question, the server AI may answer from general
  knowledge, clearly labelled (see ``rag/answer.py``).
- ``follow_up``  -> short/pronoun message that inherits the previous
  user turn for retrieval.

Routing also picks the corpus sources that match the topic (Berlin
questions search Berlin docs first, science questions the science
doc, ...) so users never have to touch a source filter. The web
layer falls back to searching everything when the routed subset
does not produce a confident answer, so routing can only speed
things up and sharpen results — never hide an answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import normalize, tokenize

# Friendly labels for the "Used: ..." chip in the UI.
SOURCE_LABELS = {
    "world-geography.md": "World geography",
    "science-and-space.md": "Science & space",
    "history-highlights.md": "History",
    "technology-and-ai.md": "Technology & AI",
    "health-and-body.md": "Health & body",
    "environment-and-climate.md": "Environment & climate",
    "berlin-and-germany-life.md": "Berlin & Germany life",
    "berlin-admin.md": "Berlin admin",
    "werkstudent-basics.md": "Werkstudent rules",
    "applications-and-cv.md": "Applications & CV",
    "interviews.md": "Interviews",
    "jobs-and-careers.md": "Jobs & careers",
    "money-and-taxes-germany.md": "Money & taxes (Germany)",
    "languages-of-the-world.md": "Languages",
    "werkstudent_faq.jsonl": "Werkstudent FAQ dataset",
    "german_work_vocab.csv": "German work vocabulary",
    "job_skills_dataset.csv": "Job skills dataset",
    "cv_keywords.json": "CV keywords dataset",
    "world_qa.jsonl": "World Q&A dataset",
    "__uploads__": "Your uploaded documents",
}

# Topic -> corpus sources searched first for that topic. Order is
# display order for the "Used" chip; retrieval itself is score-based.
_TOPIC_SOURCES: tuple[tuple[frozenset, tuple[str, ...]], ...] = (
    (frozenset({
        "berlin", "germany", "german", "deutschland", "anmeldung",
        "registration", "bürgeramt", "buergeramt", "nahverkehr",
        "u-bahn", "s-bahn", "ubahn", "sbahn", "brandenburg",
        "deutsch", "leben",
    }), ("berlin-and-germany-life.md", "berlin-admin.md",
         "werkstudent-basics.md", "world_qa.jsonl")),
    (frozenset({
        "werkstudent", "working", "student", "hours", "semester",
        "minijob", "mini-job", "part-time", "teilzeit", "stunden",
    }), ("werkstudent-basics.md", "werkstudent_faq.jsonl",
         "world_qa.jsonl", "berlin-and-germany-life.md",
         "jobs-and-careers.md")),
    (frozenset({
        "cv", "resume", "lebenslauf", "bewerbung", "application",
        "cover", "anschreiben", "interview", "job", "career",
        "skills", "hiring", "recruiter", "praktikum", "internship",
    }), ("applications-and-cv.md", "interviews.md",
         "jobs-and-careers.md", "cv_keywords.json",
         "job_skills_dataset.csv", "german_work_vocab.csv",
         "world_qa.jsonl")),
    (frozenset({
        "capital", "country", "countries", "river", "mountain",
        "ocean", "sea", "continent", "city", "cities", "island",
        "desert", "geography", "hauptstadt", "land", "fluss",
        "berg", "insel", "paris", "france", "eiffel",
    }), ("world-geography.md", "world_qa.jsonl", "history-highlights.md")),
    (frozenset({
        "science", "space", "planet", "moon", "mars", "earth",
        "sun", "star", "physics", "chemistry", "biology",
        "photosynthesis", "gravity", "atom", "evolution", "wasser",
        "wissenschaft", "weltraum", "erde", "mond",
    }), ("science-and-space.md", "world_qa.jsonl",
         "environment-and-climate.md")),
    (frozenset({
        "history", "war", "century", "ancient", "empire", "king",
        "queen", "revolution", "geschichte", "krieg", "jahrhundert",
        "built", "founded", "invented",
    }), ("history-highlights.md", "world_qa.jsonl", "world-geography.md")),
    (frozenset({
        "computer", "software", "ai", "artificial", "intelligence",
        "machine", "learning", "python", "internet", "technology",
        "data", "algorithm", "robot", "technologie", "daten",
    }), ("technology-and-ai.md", "world_qa.jsonl", "jobs-and-careers.md")),
    (frozenset({
        "health", "body", "heart", "brain", "doctor", "disease",
        "sleep", "food", "exercise", "gesundheit", "körper",
        "koerper", "herz", "gehirn", "arzt",
    }), ("health-and-body.md", "world_qa.jsonl")),
    (frozenset({
        "climate", "environment", "weather", "rain", "carbon",
        "energy", "solar", "wind", "umwelt", "klima", "wetter",
        "energie", "water", "cycle",
    }), ("environment-and-climate.md", "science-and-space.md",
         "world_qa.jsonl")),
    (frozenset({
        "money", "tax", "taxes", "salary", "gehalt", "steuer",
        "bank", "rent", "miete", "insurance", "versicherung",
        "krankenversicherung", "cost", "price", "euro", "geld",
    }), ("money-and-taxes-germany.md", "berlin-and-germany-life.md",
         "werkstudent-basics.md", "german_work_vocab.csv")),
    (frozenset({
        "language", "languages", "word", "mean", "means", "meaning",
        "translate", "translation", "sprache", "wort", "bedeutet",
        "übersetzung", "uebersetzung", "vocabulary", "vokabeln",
    }), ("languages-of-the-world.md", "german_work_vocab.csv",
         "world_qa.jsonl")),
)

_GREETING_WORDS = frozenset({
    "hi", "hello", "hey", "hiya", "yo", "hallo", "servus", "moin",
    "greetings", "namaste",
})
_GREETING_PHRASES = (
    "good morning", "good afternoon", "good evening", "guten morgen",
    "guten tag", "guten abend", "wie gehts", "wie geht es",
    "how are you", "how is it going", "whats up", "what's up",
    "alles klar",
)
_THANKS_WORDS = frozenset({
    "thanks", "thank", "thx", "danke", "dankeschön", "dankeschoen",
    "vielen", "great", "awesome", "perfect", "super", "toll",
    "klasse", "nice", "cool", "ok", "okay", "gut", "bye", "tschüss",
    "tschuess", "goodbye", "ciao",
})
_HELP_PHRASES = (
    "who are you", "what are you", "what can you do", "what do you do",
    "help me", "help", "wer bist du", "was kannst du", "was machst du",
    "hilfe", "your name", "dein name", "introduce yourself",
)
_IMAGE_WORDS = frozenset({
    "picture", "pictures", "image", "images", "photo", "photos",
    "bild", "bilder", "foto", "fotos",
})
_IMAGE_VERBS = frozenset({
    "show", "zeige", "zeigen", "zeig", "display", "see", "sehen",
    "look", "aussieht", "aussehen",
})
_CV_WORDS = frozenset({
    "cv", "resume", "lebenslauf",
})
_CV_PHRASES = (
    "my cv", "my resume", "mein lebenslauf", "meinen lebenslauf",
    "summarise my", "summarize my", "skills in my", "improve my",
    "match my", "job description", "stellenbeschreibung",
    "summarise this", "summarize this", "summarise the document",
    "summarize the document", "this document", "my document",
    "uploaded", "hochgeladen", "dieses dokument", "mein dokument",
)
# Explicit "answer from documents only" requests: these must abstain
# rather than fall through to a general AI answer.
_DOCUMENT_ONLY_PHRASES = (
    "in the document", "in my document", "in this document",
    "according to the document", "according to my", "in my cv",
    "in my resume", "in meinem lebenslauf", "im dokument",
    "in den dokumenten", "from the document", "from my cv",
    "uploaded document", "uploaded file",
)
_GERMAN_MARKERS = frozenset({
    "der", "die", "das", "und", "ist", "wie", "was", "ich", "mein",
    "meine", "meinen", "für", "fuer", "mit", "von", "den", "ein",
    "eine", "nicht", "kann", "bitte", "danke", "hallo", "deutsch",
    "lebenslauf", "bewerbung", "werkstudent", "stunden", "arbeit",
    "geht", "bist", "du", "zeig", "bilder", "erzähl", "erzaehl",
    "mehr", "dazu", "einfach", "erklär", "erklaer",
})


@dataclass
class Route:
    """Classification of one user message."""

    intent: str  # greeting|thanks|help|image|cv|document|follow_up
    language: str = "en"  # "en" | "de"
    sources: list[str] = field(default_factory=list)  # auto-picked
    source_labels: list[str] = field(default_factory=list)
    wants_images: bool = False
    image_query: str = ""
    document_only: bool = False
    use_uploads: bool = False
    needs_upload: bool = False

    def to_dict(self) -> dict:
        return {
            "intent": self.intent,
            "language": self.language,
            "sources": list(self.sources),
            "source_labels": list(self.source_labels),
            "wants_images": self.wants_images,
            "document_only": self.document_only,
            "use_uploads": self.use_uploads,
            "needs_upload": self.needs_upload,
        }


def detect_language(text: str) -> str:
    words = set(tokenize(text))
    raw = text.lower()
    if any(ch in raw for ch in "äöüß"):
        return "de"
    if words & {"hallo", "servus", "moin", "danke", "tschüss"}:
        return "de"
    hits = len(words & _GERMAN_MARKERS)
    return "de" if hits >= 2 else "en"


def _clean_image_query(text: str) -> str:
    cleaned = re.sub(
        r"^(please\s+)?(show|display|zeige?|zeigen|zeig)\s+(me\s+|mir\s+)?"
        r"(pictures?|images?|photos?|bilder|fotos?)\s+(of|from|von|vom|der|des)?\s*",
        "", text.strip(), flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\b(pictures?|images?|photos?|bilder|fotos?)\b", "", cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?.!")
    return cleaned or text.strip()


def topic_sources(text: str) -> list[str]:
    """Corpus sources matching the message topic, best topics first."""
    words = set(tokenize(text)) | {
        normalize(w) for w in re.findall(r"[a-zäöüß-]+", text.lower())
    }
    scored: list[tuple[int, int, tuple[str, ...]]] = []
    for index, (keywords, sources) in enumerate(_TOPIC_SOURCES):
        hits = len(words & keywords)
        if hits:
            scored.append((-hits, index, sources))
    scored.sort()
    picked: list[str] = []
    for _neg_hits, _index, sources in scored[:3]:
        for source in sources:
            if source not in picked:
                picked.append(source)
    return picked[:8]


def classify(
    text: str,
    *,
    has_uploads: bool = False,
    has_history: bool = False,
) -> Route:
    """Classify one message and auto-pick its sources."""
    raw = (text or "").strip()
    lowered = raw.lower().strip(" ?.!…")
    words = tokenize(raw)
    word_set = set(words)
    language = detect_language(raw)

    route = Route(intent="document", language=language)
    route.sources = topic_sources(raw)
    route.source_labels = [
        SOURCE_LABELS.get(s, s) for s in route.sources[:3]
    ]
    route.document_only = any(p in lowered for p in _DOCUMENT_ONLY_PHRASES)

    # --- smalltalk: short messages that are only a greeting/thanks ---
    is_greeting_phrase = any(lowered.startswith(p) for p in _GREETING_PHRASES)
    greeting_only = (
        bool(word_set & _GREETING_WORDS) and len(words) <= 4
        and not (word_set & {"what", "how", "why", "when", "where",
                             "was", "wie", "warum", "wann", "wo"})
    )
    if greeting_only or (is_greeting_phrase and len(words) <= 6):
        route.intent = "greeting"
        route.sources, route.source_labels = [], []
        return route
    if word_set and word_set <= (_THANKS_WORDS | {"you", "dir", "ihnen",
                                                 "viel", "much", "so",
                                                 "very", "a", "lot"}):
        route.intent = "thanks"
        route.sources, route.source_labels = [], []
        return route
    if any(lowered == p or lowered.startswith(p + " ")
           for p in _HELP_PHRASES) and len(words) <= 8:
        route.intent = "help"
        route.sources, route.source_labels = [], []
        return route

    # --- image intent -------------------------------------------------
    if word_set & _IMAGE_WORDS or (
        word_set & _IMAGE_VERBS and len(words) <= 10
        and any(w in lowered for w in ("picture", "image", "photo",
                                       "bild", "foto", "look like",
                                       "aussieht"))
    ):
        route.intent = "image"
        route.wants_images = True
        route.image_query = _clean_image_query(raw)

    # --- CV / uploaded-document intent --------------------------------
    cv_phrase = any(p in lowered for p in _CV_PHRASES)
    if word_set & _CV_WORDS or cv_phrase:
        if route.intent != "image":
            route.intent = "cv"
        route.use_uploads = has_uploads
        # Only own-document references need an upload; generic CV
        # advice ("How do I write a CV?") answers from the corpus.
        route.needs_upload = not has_uploads and cv_phrase
        route.document_only = route.document_only or cv_phrase
        if has_uploads:
            route.sources = ["__uploads__"] + [
                s for s in route.sources if s != "__uploads__"
            ]
            route.source_labels = ["Your uploaded documents"] + [
                label for label in route.source_labels
                if label != "Your uploaded documents"
            ][:2]

    # --- follow-up ------------------------------------------------------
    follow_markers = {"it", "that", "this", "them", "more", "davon",
                      "dazu", "und", "einfach", "simply"}
    if (route.intent == "document" and has_history
            and (len(words) <= 6 or word_set & follow_markers)
            and not route.sources):
        route.intent = "follow_up"

    return route
