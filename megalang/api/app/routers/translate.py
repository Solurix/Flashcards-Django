from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.translate import TranslateRequest, TranslateResponse
from app.services.translation import TranslationService
from app.services.translation_types import TranslationRequest

router = APIRouter(prefix="/translate", tags=["translate"])


def get_translation_service(db: AsyncSession = Depends(get_db)) -> TranslationService:
    return TranslationService(db)


@router.post("", response_model=TranslateResponse)
async def translate(
    body: TranslateRequest,
    _user: User = Depends(get_current_user),
    service: TranslationService = Depends(get_translation_service),
) -> TranslateResponse:
    try:
        result = await service.translate(
            TranslationRequest(
                source=body.source,
                src_lang=body.src_lang,
                tgt_lang=body.tgt_lang,
                context=body.context,
                enrich=body.enrich,
            )
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return TranslateResponse(**result.model_dump())
