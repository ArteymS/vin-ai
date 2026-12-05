"""Auth & Mobile Push Device Registration API v1."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.config import settings
from backend.database import db
from backend.schemas import PushDeviceRegisterRequest, TokenRequest, TokenResponse
from backend.security import create_access_token, get_optional_user_id

router = APIRouter(prefix="/auth", tags=["Auth & Mobile"])


@router.post("/token", response_model=TokenResponse, summary="Получить JWT токен (Web / Mobile / Mini App)")
async def issue_token(req: TokenRequest) -> TokenResponse:
    uid = req.unified_user_id or await db.resolve_unified_user(
        channel=req.channel,
        phone=req.phone,
        profile_type=req.profile_type,
    )
    token = create_access_token(subject=uid, profile_type=req.profile_type, channel=req.channel)
    return TokenResponse(
        access_token=token,
        unified_user_id=uid,
        profile_type=req.profile_type,
        expires_in_seconds=settings.jwt_access_ttl_minutes * 60,
    )


@router.post("/push/register", summary="Регистрация мобильного устройства для FCM (Android) / APNs (iOS)")
async def register_push_device(
    req: PushDeviceRegisterRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> dict:
    return await db.register_push_device(
        unified_user_id=unified_user_id,
        platform=req.platform,
        token=req.token,
        device_model=req.device_model,
    )
