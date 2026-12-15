"""FastAPI HTTP and WebSocket routes for Adaptive AI Interviews & Speech."""

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_factory
from app.core.security import (
    CurrentUser,
    Role,
    decode_access_token,
    get_current_user,
    require_roles,
)
from app.modules.interviews.schemas import (
    InterviewResponse,
    InterviewScheduleRequest,
    InterviewTurnCreateRequest,
    InterviewTurnReplyResponse,
    LiveKitTokenResponse,
)
from app.modules.interviews.service import InterviewService
from app.modules.interviews.speech import SpeechService

router = APIRouter(tags=["AI Interviews & Real-Time Speech"])
service = InterviewService()
speech_service = SpeechService()


@router.post(
    "/api/v1/interviews",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED,
)
async def schedule_interview(
    payload: InterviewScheduleRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> InterviewResponse:
    return await service.schedule_interview(db, current_user, payload)


@router.get("/api/v1/interviews", response_model=list[InterviewResponse])
async def list_interviews(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[InterviewResponse]:
    return await service.list_interviews(db, current_user)


@router.get("/api/v1/interviews/{interview_id}", response_model=InterviewResponse)
async def get_interview(
    interview_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InterviewResponse:
    return await service.get_interview(db, current_user, interview_id)


@router.post("/api/v1/interviews/{interview_id}/start", response_model=InterviewResponse)
async def start_interview(
    interview_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InterviewResponse:
    return await service.start_interview(db, current_user, interview_id)


@router.post(
    "/api/v1/interviews/{interview_id}/turns",
    response_model=InterviewTurnReplyResponse,
)
async def submit_interview_turn(
    interview_id: str,
    payload: InterviewTurnCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InterviewTurnReplyResponse:
    return await service.submit_turn(db, current_user, interview_id, payload)


@router.post("/api/v1/interviews/{interview_id}/complete", response_model=InterviewResponse)
async def complete_interview(
    interview_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InterviewResponse:
    return await service.complete_interview(db, current_user, interview_id)


@router.get("/api/v1/interviews/{interview_id}/ics", response_class=PlainTextResponse)
async def download_ics(
    interview_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    ics = await service.export_ics(db, current_user, interview_id)
    return PlainTextResponse(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="interview-{interview_id}.ics"'},
    )


@router.get("/api/v1/interviews/{interview_id}/livekit-token", response_model=LiveKitTokenResponse)
async def get_livekit_token(
    interview_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LiveKitTokenResponse:
    await service.get_interview(db, current_user, interview_id)
    data = speech_service.create_livekit_token(
        interview_id=interview_id, participant_identity=current_user.user_id
    )
    return LiveKitTokenResponse(**data)


@router.websocket("/ws/interviews/{interview_id}")
async def interview_websocket(
    websocket: WebSocket,
    interview_id: str,
    token: str = Query(...),
) -> None:
    """Real-time WebSocket interview stream supporting text, STT/TTS chunks, and barge-in."""
    try:
        user = decode_access_token(token)
    except Exception:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    factory = get_session_factory()

    try:
        async with factory() as db:
            interview = await service.start_interview(db, user, interview_id)
            await websocket.send_json(
                {"type": "session_ready", "interview": interview.model_dump(mode="json")}
            )

        while True:
            event = await websocket.receive_json()
            ev_type = event.get("type", "candidate_message")

            if ev_type == "barge_in":
                await websocket.send_json({"type": "tts_cancelled"})
                continue

            text_input = str(event.get("content", "")).strip()
            if ev_type == "audio_chunk":
                text_input = await speech_service.transcribe_audio(
                    b"audio", transcript_hint=str(event.get("transcript_hint", ""))
                )
                await websocket.send_json({"type": "stt_transcript", "text": text_input})

            if not text_input:
                continue

            async with factory() as db:
                result = await service.submit_turn(
                    db,
                    user,
                    interview_id,
                    InterviewTurnCreateRequest(content=text_input),
                )

            # Sentence-chunked streaming for low-latency TTS
            for sentence in speech_service.split_sentences(result.ai_turn.content):
                audio_b64 = await speech_service.synthesize_speech(sentence)
                await websocket.send_json(
                    {"type": "tts_sentence", "text": sentence, "audio_base64": audio_b64}
                )

            await websocket.send_json(
                {
                    "type": "ai_done",
                    "ai_turn": result.ai_turn.model_dump(mode="json"),
                    "status": result.interview.status,
                    "current_stage": result.interview.current_stage,
                }
            )
    except WebSocketDisconnect:
        return
