from abc import ABC, abstractmethod
from pathlib import Path
from typing import List


class STTProvider(ABC):
    @abstractmethod
    async def transcribe(self, audio_path: Path, source_lang: str) -> List[dict]:
        """Return list of {start, end, text, confidence} segments."""


class TranslateProvider(ABC):
    @abstractmethod
    async def translate(
        self, text: str, source_lang: str, target_lang: str, locked_terms: List[str]
    ) -> str:
        """Translate text while preserving locked technical terms in English."""


class TTSProvider(ABC):
    @abstractmethod
    async def synthesize(self, text: str, target_lang: str, out_path: Path) -> Path:
        """Generate speech audio and save it to out_path."""
