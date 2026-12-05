"""Unified Omnichannel Gateway linking web, mobile, MAX, Telegram, and VK via unified_user_id."""

from __future__ import annotations

from typing import Any, Dict, Optional

from backend.agent_orchestrator import orchestrator
from backend.database import db
from backend.schemas import AgentChatRequest, AgentChatResponse


class OmnichannelGateway:
    """Single entry point for all messenger & app channels without duplicating business logic."""

    async def handle_incoming(
        self,
        channel: str,
        external_user_id: str,
        message: str,
        vehicle_type: str = "passenger",
        profile_type: str = "b2c",
        city: str = "moskva",
        attachment_type: str = "text",
        attachment_text: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> Dict[str, Any]:
        unified_user_id = await db.resolve_unified_user(
            channel=channel,
            external_user_id=external_user_id,
            phone=phone,
            profile_type=profile_type,
        )

        req = AgentChatRequest(
            message=message,
            vehicle_type=vehicle_type,  # type: ignore[arg-type]
            profile_type=profile_type,  # type: ignore[arg-type]
            city=city,
            attachment_type=attachment_type,  # type: ignore[arg-type]
            attachment_text=attachment_text,
            channel=channel,  # type: ignore[arg-type]
            unified_user_id=unified_user_id,
        )
        agent_resp: AgentChatResponse = await orchestrator.process_query(req, unified_user_id)
        return {
            "unified_user_id": unified_user_id,
            "channel": channel,
            "external_user_id": external_user_id,
            "agent_response": agent_resp,
        }


omnichannel_gateway = OmnichannelGateway()
