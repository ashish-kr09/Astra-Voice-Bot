from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from astra.core.language import SUPPORTED_LANGUAGES, detect_language
from astra.services.runtime import Runtime

router = APIRouter()


class DetectIn(BaseModel):
    text: str = Field(max_length=4000)


@router.get("/languages")
async def get_languages() -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    return {
        "mode": runtime.settings.reply_language,
        "auto_detect": runtime.settings.reply_language == "auto",
        "supported": [{"code": code, "name": name} for code, name in SUPPORTED_LANGUAGES.items()],
    }


@router.post("/languages/detect")
async def detect(body: DetectIn) -> dict[str, object]:
    return detect_language(body.text).to_dict()
