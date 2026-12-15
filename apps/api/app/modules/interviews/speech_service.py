"""Speech-to-Text (Whisper), Text-to-Speech, and LiveKit room token adapter."""

import base64

from app.core.config import get_settings


class SpeechService:
    """Deterministic speech adapter with mock offline support and LiveKit room metadata."""

    async def transcribe_audio(self, audio_bytes: bytes, hint_text: str = "") -> str:
        settings = get_settings()
        if settings.speech_provider == "mock" or not audio_bytes:
            return hint_text or "Candidate audio transcribed clearly."
        # Production hook for Whisper API / Deepgram streaming STT
        return hint_text or "Transcribed audio segment."

    async def synthesize_sentence(self, text: str) -> dict[str, str]:
        """Convert a single streamed LLM sentence into TTS payload metadata."""
        encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        return {
            "provider": get_settings().speech_provider,
            "sentence": text,
            "audio_mime": "audio/mpeg",
            "mock_payload_b64": encoded[:120],
        }

    def get_livekit_session_info(self, interview_id: str, participant_id: str) -> dict[str, str]:
        """Return WebRTC / LiveKit connection metadata (mocked when keys are unset)."""
        settings = get_settings()
        return {
            "room_name": f"interview-{interview_id}",
            "participant": participant_id,
            "livekit_url": settings.livekit_url or "wss://mock-livekit.local",
            "mode": "livekit" if settings.livekit_api_key else "websocket-simulated",
        }
