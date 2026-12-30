"""Single source of truth for word tokenization, stop-words, and ISL vocabulary lookup.

NOTE: Entries in VOCAB_GLOSSES represent placeholder vocabulary slots ready to be
bound to licensed SiGML assets. No ISL signs are invented here.
"""

import re
from typing import List

from ..models import CoverageStats, TranscriptSegment, WordToken

VOCAB_GLOSSES = {
    "hello", "welcome", "today", "learn", "understand", "example", "question", "answer",
    "start", "stop", "next", "first", "second", "last", "number", "name", "value", "data",
    "code", "program", "computer", "memory", "store", "save", "read", "write", "print",
    "input", "output", "file", "folder", "variable", "function", "return", "loop", "repeat",
    "condition", "if", "else", "true", "false", "array", "list", "index", "pointer",
    "string", "integer", "boolean", "object", "class", "method", "parameter", "argument",
    "error", "bug", "fix", "test", "run", "build", "check", "compare", "equal", "add",
    "subtract", "count", "sum", "zero", "one", "two", "three", "size", "length", "fast",
    "slow", "simple", "important", "step", "order", "search", "sort", "stack", "queue",
    "tree", "node", "graph", "algorithm", "key", "map", "copy", "delete", "create",
    "update", "open", "close", "show", "find", "change", "same", "different", "end",
    "we", "you", "this", "each", "every", "box", "line", "time", "result", "help",
}

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "in", "to", "for", "on", "at", "by", "with", "from", "as", "into",
    "that", "which", "it", "its", "or", "and", "so", "then", "than", "very",
    "just", "also", "our", "your", "can", "will", "would", "should", "could",
    "let", "lets", "let's", "now", "here", "there", "have", "has", "had", "do", "does",
}

NON_LATIN_NOTICE = (
    "ISL vocabulary lookup currently supports English (Latin) source text only. "
    "Non-Latin words are marked unsupported rather than skipped."
)


def _has_non_latin_letters(text: str) -> bool:
    return any(ch.isalpha() and ord(ch) > 127 for ch in text)


def _clean_unicode_word(word: str) -> str:
    # Keep Unicode letters, digits, combining marks, and apostrophe; strip punctuation
    return "".join(
        ch for ch in word.lower() if ch.isalnum() or ch == "'" or (ord(ch) > 127 and ch != "।")
    ).strip("'")


def tokenize_text(
    text: str, start: float, end: float, locked: List[str]
) -> List[WordToken]:
    locked_set = {t.strip().lower() for t in locked if t and t.strip()}
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    step = (end - start) / len(words)
    out: List[WordToken] = []

    for i, w in enumerate(words):
        if _has_non_latin_letters(w):
            norm = _clean_unicode_word(w) or w.strip()
            status = "unsupported"
            gloss = None
        else:
            norm = re.sub(r"[^a-z0-9']", "", w.lower())
            if not norm or norm in STOP_WORDS:
                status = "skipped"
                gloss = None
            elif norm in VOCAB_GLOSSES:
                status = "signed"
                gloss = norm.upper()
            elif norm.endswith("s") and len(norm) > 3 and norm[:-1] in VOCAB_GLOSSES:
                norm = norm[:-1]
                status = "signed"
                gloss = norm.upper()
            else:
                status = "fingerspelled"
                gloss = norm.upper()

        out.append(
            WordToken(
                word=w,
                normalized=norm,
                start=round(start + i * step, 2),
                end=round(start + (i + 1) * step, 2),
                status=status,
                locked=norm in locked_set,
                gloss=gloss,
            )
        )
    return out


def compute_coverage(segments: List[TranscriptSegment]) -> CoverageStats:
    s = f = k = u = 0
    for seg in segments:
        for w in seg.words:
            if w.status == "signed":
                s += 1
            elif w.status == "fingerspelled":
                f += 1
            elif w.status == "unsupported":
                u += 1
            else:
                k += 1
    total_count = s + f + k + u
    denom = max(total_count, 1)
    isl_supported = u == 0
    return CoverageStats(
        total=total_count,
        signed=s,
        fingerspelled=f,
        skipped=k,
        unsupported=u,
        signedPct=round(s / denom * 100),
        fingerspelledPct=round(f / denom * 100),
        skippedPct=round(k / denom * 100),
        unsupportedPct=round(u / denom * 100),
        islSupported=isl_supported,
        islNotice=None if isl_supported else NON_LATIN_NOTICE,
    )
