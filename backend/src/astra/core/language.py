"""Offline language detection and multilingual response guidance.

Detection is deliberately dependency-free: Unicode script analysis plus compact
lexicon scoring for Latin-script languages, including Romanized Hindi (Hinglish).
The LLM receives the detected language as a strong hint and is instructed to
match the user's language, including switching languages mid-conversation.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "hi-Latn": "Hinglish (Romanized Hindi)",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "ru": "Russian",
    "uk": "Ukrainian",
    "ar": "Arabic",
    "fa": "Persian",
    "he": "Hebrew",
    "el": "Greek",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "th": "Thai",
    "bn": "Bengali",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "ur": "Urdu",
}

# Script name -> language code / script label.
_SCRIPT_RANGES: list[tuple[str, str, int, int]] = [
    ("Devanagari", "hi", 0x0900, 0x097F),
    ("Bengali", "bn", 0x0980, 0x09FF),
    ("Gurmukhi", "pa", 0x0A00, 0x0A7F),
    ("Gujarati", "gu", 0x0A80, 0x0AFF),
    ("Tamil", "ta", 0x0B80, 0x0BFF),
    ("Telugu", "te", 0x0C00, 0x0C7F),
    ("Kannada", "kn", 0x0C80, 0x0CFF),
    ("Malayalam", "ml", 0x0D00, 0x0D7F),
    ("Thai", "th", 0x0E00, 0x0E7F),
    ("Hebrew", "he", 0x0590, 0x05FF),
    ("Arabic", "ar", 0x0600, 0x06FF),
    ("Arabic", "ar", 0x0750, 0x077F),
    ("Greek", "el", 0x0370, 0x03FF),
    ("Cyrillic", "ru", 0x0400, 0x04FF),
    ("Hiragana/Katakana", "ja", 0x3040, 0x30FF),
    ("Hangul", "ko", 0xAC00, 0xD7AF),
    ("Hangul", "ko", 0x1100, 0x11FF),
    ("CJK", "zh", 0x4E00, 0x9FFF),
    ("CJK", "zh", 0x3400, 0x4DBF),
]

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)

# Strong markers are weighted 3, common function words 1.
_LATIN_LEXICON: dict[str, tuple[set[str], set[str]]] = {
    "en": (
        {
            "the",
            "is",
            "are",
            "what",
            "time",
            "date",
            "please",
            "hello",
            "thanks",
            "remind",
            "reminder",
            "note",
            "notes",
            "search",
            "open",
            "today",
            "tomorrow",
            "tell",
            "help",
            "weather",
            "latest",
            "news",
            "thank",
            "you",
            "your",
            "how",
            "who",
            "where",
            "when",
            "why",
            "current",
            "about",
            "show",
            "list",
            "create",
        },
        {
            "i",
            "a",
            "an",
            "my",
            "me",
            "to",
            "of",
            "in",
            "on",
            "for",
            "and",
            "it",
            "this",
            "that",
            "with",
            "from",
            "can",
            "do",
            "does",
            "is",
            "be",
            "at",
            "by",
            "or",
            "not",
        },
    ),
    "es": (
        {
            "hola",
            "como",
            "estas",
            "esta",
            "gracias",
            "tiempo",
            "fecha",
            "buscar",
            "nota",
            "notas",
            "recordatorio",
            "recordarme",
            "abre",
            "abrir",
            "hoy",
            "manana",
            "mañana",
            "necesito",
            "ayuda",
            "dia",
            "día",
            "por",
        },
        {
            "que",
            "qué",
            "el",
            "la",
            "los",
            "las",
            "de",
            "en",
            "y",
            "con",
            "para",
            "una",
            "un",
            "soy",
            "eres",
            "usted",
            "nosotros",
            "si",
            "sí",
            "no",
            "muy",
            "bien",
            "mal",
        },
    ),
    "fr": (
        {
            "bonjour",
            "bonsoir",
            "comment",
            "merci",
            "heure",
            "date",
            "rechercher",
            "recherche",
            "note",
            "notes",
            "rappel",
            "rappeler",
            "ouvrir",
            "aujourd",
            "besoin",
            "aide",
            "temps",
            "jours",
            "quel",
            "quelle",
        },
        {
            "ca",
            "ça",
            "va",
            "je",
            "suis",
            "tu",
            "vous",
            "le",
            "la",
            "les",
            "de",
            "des",
            "du",
            "pour",
            "avec",
            "une",
            "un",
            "et",
            "est",
            "pas",
            "oui",
            "non",
            "bien",
        },
    ),
    "de": (
        {
            "hallo",
            "guten",
            "tag",
            "danke",
            "zeit",
            "datum",
            "suchen",
            "suche",
            "notiz",
            "notizen",
            "erinnerung",
            "offnen",
            "öffnen",
            "heute",
            "morgen",
            "hilfe",
            "brauche",
            "wetter",
            "wie",
            "geht",
        },
        {
            "ich",
            "bin",
            "der",
            "die",
            "das",
            "und",
            "ist",
            "nicht",
            "mit",
            "fur",
            "für",
            "eine",
            "ein",
            "zu",
            "auf",
            "bitte",
            "ja",
            "nein",
            "du",
            "sie",
        },
    ),
    "pt": (
        {
            "ola",
            "olá",
            "oi",
            "obrigado",
            "obrigada",
            "hora",
            "data",
            "buscar",
            "pesquisar",
            "nota",
            "notas",
            "lembrete",
            "lembrar",
            "abrir",
            "hoje",
            "amanha",
            "ajuda",
            "dia",
            "tempo",
            "preciso",
        },
        {
            "como",
            "vai",
            "voce",
            "você",
            "eu",
            "sou",
            "nao",
            "não",
            "sim",
            "para",
            "com",
            "uma",
            "um",
            "de",
            "do",
            "da",
            "em",
            "e",
            "estou",
            "me",
            "por",
            "favor",
        },
    ),
    "it": (
        {
            "ciao",
            "buongiorno",
            "buonasera",
            "grazie",
            "ora",
            "data",
            "cercare",
            "cerca",
            "nota",
            "note",
            "promemoria",
            "ricordare",
            "aprire",
            "oggi",
            "domani",
            "aiuto",
            "tempo",
            "giorno",
            "come",
            "stai",
        },
        {
            "sono",
            "il",
            "la",
            "lo",
            "di",
            "per",
            "con",
            "una",
            "un",
            "e",
            "non",
            "che",
            "mi",
            "ti",
            "si",
            "a",
            "in",
            "da",
            "prego",
            "sì",
            "no",
        },
    ),
    "tr": (
        {
            "merhaba",
            "nasil",
            "nasıl",
            "iyisin",
            "tesekkur",
            "teşekkür",
            "saat",
            "tarih",
            "arama",
            "not",
            "hatirlatici",
            "hatırlatıcı",
            "ac",
            "aç",
            "bugun",
            "bugün",
            "yarın",
            "yardim",
            "yardım",
            "hava",
            "durum",
        },
        {
            "ve",
            "bir",
            "icin",
            "için",
            "ile",
            "ben",
            "sen",
            "siz",
            "evet",
            "hayir",
            "hayır",
            "lütfen",
            "lutfen",
            "ne",
            "nasıl",
            "mı",
            "mi",
            "bu",
            "şu",
        },
    ),
    "id": (
        {
            "halo",
            "apa",
            "kabar",
            "terima",
            "kasih",
            "jam",
            "tanggal",
            "cari",
            "catatan",
            "pengingat",
            "buka",
            "hari",
            "ini",
            "besok",
            "tolong",
            "bantuan",
            "cuaca",
            "waktu",
        },
        {
            "dan",
            "yang",
            "untuk",
            "dengan",
            "di",
            "ke",
            "dari",
            "saya",
            "kamu",
            "anda",
            "tidak",
            "ya",
            "sudah",
            "akan",
            "ada",
            "pada",
        },
    ),
    "vi": (
        {
            "chào",
            "chao",
            "xin",
            "cảm",
            "cam",
            "ơn",
            "giờ",
            "gio",
            "ngày",
            "ngay",
            "tìm",
            "tim",
            "ghi",
            "chú",
            "chu",
            "nhắc",
            "nhac",
            "mở",
            "mo",
            "hôm",
            "nay",
            "trợ",
            "tro",
            "giúp",
            "giup",
            "bạn",
            "ban",
            "thế",
            "the",
            "nào",
            "nao",
        },
        {
            "và",
            "va",
            "của",
            "cua",
            "là",
            "la",
            "không",
            "khong",
            "với",
            "voi",
            "cho",
            "tôi",
            "toi",
            "tại",
            "tai",
            "ở",
            "o",
            "được",
            "duoc",
        },
    ),
}

_HINGLISH_STRONG = {
    "namaste",
    "namaskar",
    "kaise",
    "kya",
    "hai",
    "hain",
    "batao",
    "bataiye",
    "chahiye",
    "nahi",
    "nahin",
    "haan",
    "aap",
    "tum",
    "shukriya",
    "dhanyavaad",
    "dhanyavad",
    "kripya",
    "karna",
    "karo",
    "kahan",
    "kaun",
    "kyun",
    "kyu",
    "kitna",
    "theek",
    "thik",
    "accha",
    "acha",
    "yaar",
    "bhai",
    "waqt",
    "samay",
    "zindagi",
    "kaam",
    "kuch",
    "lekin",
    "agar",
    "bhi",
    "kis",
    "tarah",
}
_HINGLISH_WEAK = {
    "mein",
    "main",
    "mera",
    "mere",
    "meri",
    "ho",
    "na",
    "re",
    "to",
    "par",
    "aur",
    "sab",
    "kal",
    "aaj",
    "abhi",
    "thoda",
    "thodi",
    "bahut",
    "sahi",
    "galat",
    "bolo",
    "suno",
    "dekho",
    "do",
    "le",
    "jao",
    "aao",
    "raho",
    "hoon",
    "hun",
    "thi",
    "tha",
    "the",
    "kar",
    "kare",
    "hoga",
    "hogaya",
    "chal",
    "chalo",
    "bata",
    "sun",
    "dost",
}

_ACCENT_HINTS: list[tuple[str, set[str]]] = [
    ("es", {"ñ", "¿", "¡"}),
    ("fr", {"œ", "ç", "à", "è", "ê", "ô"}),
    ("de", {"ß", "ä", "ö", "ü"}),
    ("pt", {"ã", "õ"}),
    ("tr", {"ğ", "ş", "ı", "İ"}),
    ("vi", {"ă", "â", "đ", "ê", "ô", "ơ", "ư"}),
]


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    name: str
    confidence: float
    script: str

    def to_dict(self) -> dict[str, object]:
        return {
            "language": self.language,
            "name": self.name,
            "confidence": self.confidence,
            "script": self.script,
        }


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _count_scripts(text: str) -> tuple[dict[str, int], int]:
    counts: dict[str, int] = {}
    letters = 0
    for ch in text:
        if not ch.isalpha():
            continue
        letters += 1
        cp = ord(ch)
        if (0x0041 <= cp <= 0x005A) or (0x0061 <= cp <= 0x007A) or (0x00C0 <= cp <= 0x024F):
            script = "Latin"
        else:
            script = "Other"
            for name, _code, low, high in _SCRIPT_RANGES:
                if low <= cp <= high:
                    script = name
                    break
        counts[script] = counts.get(script, 0) + 1
    return counts, letters


def _script_language(script: str) -> str | None:
    for name, code, _low, _high in _SCRIPT_RANGES:
        if name == script:
            return code
    return None


def detect_language(text: str) -> LanguageDetection:
    """Detect the dominant language of a user message, without network calls."""

    if not text.strip():
        return LanguageDetection("en", SUPPORTED_LANGUAGES["en"], 0.5, "Latin")

    counts, letters = _count_scripts(text)
    non_latin = {
        script: count for script, count in counts.items() if script != "Latin" and count >= 2
    }
    if non_latin and letters:
        script, count = max(non_latin.items(), key=lambda item: item[1])
        if count / letters >= 0.25:
            code = _script_language(script) or "en"
            return LanguageDetection(
                code,
                SUPPORTED_LANGUAGES.get(code, code),
                0.95,
                script,
            )

    normalized = _normalize(text)
    tokens = _WORD_RE.findall(normalized)
    token_set = set(tokens)

    strong_hi = token_set & _HINGLISH_STRONG
    weak_hi = token_set & _HINGLISH_WEAK
    if len(strong_hi) >= 2 or (strong_hi and len(weak_hi) >= 2):
        return LanguageDetection(
            "hi-Latn",
            SUPPORTED_LANGUAGES["hi-Latn"],
            0.85,
            "Latin",
        )

    scores: dict[str, int] = {}
    for code, (strong, common) in _LATIN_LEXICON.items():
        score = sum(3 for tok in tokens if tok in strong)
        score += sum(1 for tok in tokens if tok in common)
        for hint in _ACCENT_HINTS:
            if hint[0] == code and any(ch in text for ch in hint[1]):
                score += 3
        scores[code] = score

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0] != "en", item[0]))
    best_code, best_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0
    if best_score == 0:
        best_code, confidence = "en", 0.5
    else:
        confidence = min(0.99, 0.55 + 0.08 * best_score)
        if best_score - second_score <= 1:
            confidence -= 0.08
        confidence = round(max(0.5, confidence), 2)
    return LanguageDetection(best_code, SUPPORTED_LANGUAGES[best_code], confidence, "Latin")


def language_guidance(detection: LanguageDetection, reply_language: str = "auto") -> str:
    """System-prompt guidance that keeps Astra speaking the user's language."""

    if reply_language != "auto":
        pinned = SUPPORTED_LANGUAGES.get(reply_language, "English")
        return (
            f"Language: Always reply in {pinned}, regardless of the language the user writes in. "
            "If the user asks for a different language, follow their explicit request."
        )

    if detection.language == "hi-Latn":
        target = "natural Hinglish (Romanized Hindi), matching the user's register"
    elif detection.language == "en":
        target = "English"
    else:
        target = detection.name

    return (
        f"Language: The user's message is in {detection.name} ({detection.language}). "
        f"Reply in {target}. If the user switches language in a later message, switch with them. "
        "Tool outputs, web results, and retrieved context may be in English; express the answer "
        "in the user's language without inventing translations of quoted source material. "
        "Do not mention this language instruction unless asked."
    )
