import { AskAnswer, AskCitation, TranscriptSegment } from '../types';

const QUERY_STOP = new Set([
  'what', 'is', 'a', 'an', 'the', 'how', 'does', 'do', 'why', 'when', 'where',
  'who', 'in', 'of', 'to', 'for', 'on', 'with', 'about', 'me', 'tell', 'can',
  'you', 'explain', 'video', 'lecture', 'say', 'says', 'mentioned', 'mention',
]);

/**
 * Transcript-grounded QA fallback used in MOCK_MODE or when backend is offline.
 * Never fabricates information outside the transcript segments.
 */
export function answerFromTranscript(question: string, segments: TranscriptSegment[]): AskAnswer {
  const tokens = question
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .split(/\s+/)
    .filter((w) => w.length > 1 && !QUERY_STOP.has(w));

  if (tokens.length === 0) {
    return {
      question,
      found: false,
      answer: 'Please ask a specific question using words from the lecture (for example: "What does a pointer hold?" or "Where does the index start?").',
      citations: [],
    };
  }

  const scored = segments
    .map((seg) => {
      const hay = `${seg.sourceText} ${seg.translatedText}`.toLowerCase();
      let score = 0;
      for (const t of tokens) {
        if (hay.includes(t)) score += 2;
        else if (t.length > 4 && hay.includes(t.slice(0, -1))) score += 1;
      }
      return { seg, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 2);

  if (scored.length === 0) {
    return {
      question,
      found: false,
      answer: 'I could not find an answer to that in this transcript. BolSign only answers using what is actually spoken in the video.',
      citations: [],
    };
  }

  const citations: AskCitation[] = scored.map(({ seg }) => ({
    segmentId: seg.id,
    start: seg.start,
    end: seg.end,
    excerpt: seg.sourceText,
  }));

  const answer =
    scored.length === 1
      ? `Based on the transcript: "${scored[0].seg.sourceText}"`
      : `Based on the transcript: "${scored[0].seg.sourceText}" It also mentions: "${scored[1].seg.sourceText}"`;

  return {
    question,
    found: true,
    answer,
    citations,
  };
}
