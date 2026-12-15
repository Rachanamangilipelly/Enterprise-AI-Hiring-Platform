"""Deterministic Speech (STT / TTS) and LiveKit WebRTC room token service."""

import base64
import re
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings


class SpeechService:
    """Handles Speech-to-Text, sentence-chunked Text-to-Speech, and LiveKit room tokens."""

    async def transcribe_audio(self, audio_bytes: bytes, transcript_hint: str = "") -> str:
        """Transcribe audio bytes (mock deterministic fallback when cloud STT is not configured)."""
        settings = get_settings()
        if settings.speech_provider == "mock" or not audio_bytes:
            return transcript_hint.strip() or "Transcribed candidate audio response."
        return (
            transcript_hint.strip()
            or f"[STT-{settings.speech_provider}] Audio ({len(audio_bytes)} bytes)"
        )

    async def synthesize_speech(self, text: str) -> str:
        """Synthesize text to base64 audio payload (deterministic placeholder in mock mode)."""
        encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        return encoded

    def split_sentences(self, text: str) -> list[str]:
        """Split AI response into low-latency sentences for streaming TTS."""
        parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
        return parts or ([text.strip()] if text.strip() else [])

    def create_livekit_token(
        self, *, interview_id: str, participant_identity: str
    ) -> dict[str, str]:
        """Mint a LiveKit-compatible JWT access token for WebRTC audio/video rooms."""
        settings = get_settings()
        room_name = f"interview-{interview_id}"
        secret = settings.livekit_api_secret or settings.jwt_secret
        api_key = settings.livekit_api_key or "dev-livekit-key"
        now = datetime.now(UTC)
        payload = {
            "iss": api_key,
            "sub": participant_identity,
            "nbf": now,
            "exp": now + timedelta(hours=2),
            "video": {
                "room": room_name,
                "roomJoin": True,
                "canPublish": True,
                "canSubscribe": True,
            },
        }
        token = jwt.encode(payload, secret, algorithm="HS256")
        return {
            "room_name": room_name,
            "participant_identity": participant_identity,
            "token": token,
            "livekit_url": settings.livekit_url or "wss://mock.livekit.local",
            "mode": settings.speech_provider,
        }
