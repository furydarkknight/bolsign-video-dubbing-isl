from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class WordToken(BaseModel):
    word: str
    normalized: str
    start: float
    end: float
    status: Literal["signed", "fingerspelled", "skipped", "unsupported"]
    locked: bool = False
    gloss: Optional[str] = None


class TranscriptSegment(BaseModel):
    id: str
    start: float
    end: float
    sourceText: str
    translatedText: str
    words: List[WordToken] = Field(default_factory=list)
    confidence: Optional[float] = 0.95


class CoverageStats(BaseModel):
    total: int = 0
    signed: int = 0
    fingerspelled: int = 0
    skipped: int = 0
    unsupported: int = 0
    signedPct: int = 0
    fingerspelledPct: int = 0
    skippedPct: int = 0
    unsupportedPct: int = 0
    islSupported: bool = True
    islNotice: Optional[str] = None


class PipelineStepState(BaseModel):
    key: Literal["extract", "transcribe", "translate", "voice", "merge", "signs"]
    label: str
    status: Literal["pending", "running", "done", "skipped", "error"] = "pending"
    detail: Optional[str] = None


class DubJob(BaseModel):
    id: str
    userId: Optional[str] = None
    creditsCharged: int = 0
    redubCount: int = 0
    mediaVersion: int = 0
    title: str
    filename: str
    duration: float = 0.0
    sourceLang: str = "en-IN"
    targetLang: str = "hi-IN"
    mockMode: bool = True
    status: Literal["uploading", "processing", "awaiting_review", "ready", "error", "expired"] = "processing"
    steps: List[PipelineStepState] = Field(default_factory=list)
    segments: List[TranscriptSegment] = Field(default_factory=list)
    lockedTerms: List[str] = Field(default_factory=list)
    coverage: CoverageStats = Field(default_factory=CoverageStats)
    videoUrl: Optional[str] = None
    dubbedAudioUrl: Optional[str] = None
    dubbedVideoUrl: Optional[str] = None
    createdAt: str
    expiresAt: Optional[str] = None
    error: Optional[str] = None
    notice: Optional[str] = None


class RedubRequest(BaseModel):
    segments: List[TranscriptSegment]
    targetLang: str
    lockedTerms: List[str] = Field(default_factory=list)


class AskRequest(BaseModel):
    question: str


class AskCitation(BaseModel):
    segmentId: str
    start: float
    end: float
    excerpt: str


class AskAnswer(BaseModel):
    question: str
    answer: str
    citations: List[AskCitation] = Field(default_factory=list)
    found: bool
