import os
from typing import Any, Dict

from google import genai
from google.genai import types

from app.config.settings import settings
from app.services.json_parser import parse_json_object


class GeminiService:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY")
        self.model = model or settings.MODEL or os.getenv("MODEL", "gemini-2.5-pro")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not set")
        self.client = genai.Client(api_key=self.api_key, vertexai=False)

    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature),
        )
        text = getattr(response, "text", "") or ""
        if not text:
            raise ValueError("Gemini returned an empty response")
        return text

    def generate_json(self, prompt: str, *, temperature: float = 0.2) -> Dict[str, Any]:
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                response_mime_type="application/json",
            ),
        )
        text = getattr(response, "text", "") or ""
        if not text:
            raise ValueError("Gemini returned an empty response")
        return parse_json_object(text)
