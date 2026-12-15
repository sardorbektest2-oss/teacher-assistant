"""Özbek alifbosi: eski yozuvni (o', g', sh, ch) yangisiga (ö, ğ, ş, ç) ötkaziş.

Ikki funksiya bor:
- `to_new_alphabet` — körsatiladigan matn uçun ehtiyotkor: English sözlar (few-shot) tegilmaydi.
- `normalize_uz` — qidiruv va taqqoslaş uçun qattiq: ikkala tomon bir xil normallaşadi.
"""

import re

# Apostrof variantlari: ' ‘ ’ ʻ ʼ `
_APOSTROPHES = "'‘’ʻʼ`"
_O_APOSTROPHE = re.compile(f"([oO])[{_APOSTROPHES}]")
_G_APOSTROPHE = re.compile(f"([gG])[{_APOSTROPHES}]")
_WORD = re.compile(r"[A-Za-zÖĞŞÇöğşç]+(?:-[A-Za-zÖĞŞÇöğşç]+)*")
_CODE_SPAN = re.compile(r"(`[^`]*`)")
_DIGRAPH = re.compile(r"[sScC][hH]")

# Özbekça yozuvda uçramaydigan harf birikmalari — söz English deb hisoblanadi
_ENGLISH_MARKERS = re.compile(r"w|th|c(?!h)|ee|oo", re.IGNORECASE)

# sh/ch li English sözlar (Prompt Engineering va IT atamalari)
_ENGLISH_WORDS = frozenset(
    [
        "shot",
        "shots",
        "chain",
        "chains",
        "chaining",
        "chat",
        "chats",
        "chatbot",
        "chatbots",
        "chatgpt",
        "check",
        "checks",
        "checklist",
        "choice",
        "choices",
        "chunk",
        "chunks",
        "chunking",
        "cache",
        "caching",
        "batch",
        "batching",
        "match",
        "matching",
        "search",
        "research",
        "approach",
        "each",
        "which",
        "such",
        "much",
        "rich",
        "tech",
        "technique",
        "techniques",
        "technical",
        "schema",
        "schemas",
        "machine",
        "machines",
        "teacher",
        "coach",
        "speech",
        "touch",
        "launch",
        "branch",
        "fetch",
        "patch",
        "catch",
        "watch",
        "pitch",
        "switch",
        "sketch",
        "shell",
        "share",
        "shared",
        "short",
        "show",
        "shows",
        "should",
        "shape",
        "sharp",
        "english",
        "flash",
        "fresh",
        "push",
        "hash",
        "dash",
        "dashboard",
        "finish",
        "publish",
        "chart",
        "charts",
        "change",
        "changes",
        "channel",
        "character",
        "characters",
        "chapter",
        "cheap",
        "child",
        "chrome",
        "archive",
        "anchor",
        "anchors",
        "architecture",
        "benchmark",
        "mechanism",
        "orchestration",
        "orchestrator",
        "scheduling",
        "schedule",
        "school",
        "scholar",
        "shift",
        "sheet",
        "sheets",
        "ship",
        "shop",
        "crash",
        "cash",
        "wish",
        "bash",
        "ssh",
        "sha",
        "shadow",
        "shield",
        "bench",
        "approaches",
        "searches",
        "matches",
    ]
)


def _fix_apostrophes(text: str) -> str:
    text = _O_APOSTROPHE.sub(lambda m: "Ö" if m.group(1) == "O" else "ö", text)
    return _G_APOSTROPHE.sub(lambda m: "Ğ" if m.group(1) == "G" else "ğ", text)


def _convert_digraphs(word: str) -> str:
    def replace(match: re.Match[str]) -> str:
        pair = match.group(0)
        letter = "ş" if pair[0] in "sS" else "ç"
        return letter.upper() if pair[0].isupper() else letter

    return _DIGRAPH.sub(replace, word)


def _is_english(compound: str) -> bool:
    # Qöşma sözning bitta qismi English bölsa (few-shot), butunisi tegilmaydi
    for part in compound.split("-"):
        lower = part.lower()
        if lower in _ENGLISH_WORDS or _ENGLISH_MARKERS.search(lower):
            return True
        # ChatGPT, LangChain kabi içida katta harfi bor nomlar
        if any(char.isupper() for char in part[1:]) and not part.isupper():
            return True
    return False


def _convert_prose(prose: str) -> str:
    prose = _fix_apostrophes(prose)
    return _WORD.sub(
        lambda m: m.group(0) if _is_english(m.group(0)) else _convert_digraphs(m.group(0)),
        prose,
    )


def to_new_alphabet(text: str) -> str:
    """Körsatiladigan matnni yangi alifboga ötkazadi.

    Backtick içidagi kod va English sözlar özgarmaydi.

    Args:
        text: AI yoki foydalanuvçi matni.

    Returns:
        Yangi alifbodagi matn.
    """
    parts = _CODE_SPAN.split(text)
    return "".join(part if part.startswith("`") else _convert_prose(part) for part in parts)


def normalize_uz(text: str) -> str:
    """Qidiruv va taqqoslaş uçun normallaştiradi: kiçik harf, yangi alifbo, bitta probel.

    Args:
        text: Ixtiyoriy matn (eski yoki yangi alifboda).

    Returns:
        Normallaştirilgan matn.
    """
    lowered = _fix_apostrophes(text).lower()
    lowered = lowered.replace("sh", "ş").replace("ch", "ç")
    return " ".join(lowered.split())
