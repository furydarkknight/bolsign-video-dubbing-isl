import re
from typing import List
from ..models import AskAnswer, AskCitation, TranscriptSegment

QUERY_STOP = {
    "what", "is", "a", "an", "the", "how", "does", "do", "why", "when", "where",
    "who", "in", "of", "to", "for", "on", "with", "about", "me", "tell", "can",
    "you", "explain", "video", "lecture", "say", "says", "mentioned", "mention",
}


def answer_from_transcript(question: str, segments: List[TranscriptSegment]) -> AskAnswer:
    tokens = [
        w
        for w in re.sub(r"[^a-z0-9\s]", " ", question.lower()).split()
        if len(w) > 1 and w not in QUERY_STOP
    ]
    if not tokens:
        return AskAnswer(
            question=question,
            found=False,
            answer="Please ask a specific question using words from the lecture.",
            citations=[],
        )

    scored = []
    for seg in segments:
        hay = f"{seg.sourceText} {seg.translatedText}".lower()
        score = 0
        for t in tokens:
            if t in hay:
                score += 2
            elif len(t) > 4 and t[:-1] in hay:
                score += 1
        if score > 0:
            scored.append((score, seg))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:2]

    if not top:
        return AskAnswer(
            question=question,
            found=False,
            answer="I could not find an answer to that in this transcript. BolSign only answers using what is spoken in the video.",
            citations=[],
        )

    citations = [
        AskCitation(segmentId=s.id, start=s.start, end=s.end, excerpt=s.sourceText)
        for _, s in top
    ]
    if len(top) == 1:
        ans = f'Based on the transcript: "{top[0][1].sourceText}"'
    else:
        ans = f'Based on the transcript: "{top[0][1].sourceText}" It also mentions: "{top[1][1].sourceText}"'

    return AskAnswer(question=question, found=True, answer=ans, citations=citations)
