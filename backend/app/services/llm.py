import json
import logging
import re
import time
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel
import requests

from app.config import settings

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


def generate_structured(
    *,
    prompt: str,
    schema: type[SchemaT],
    fallback: SchemaT,
) -> SchemaT:
    if settings.openai_api_key:
        try:
            return _generate_openai(prompt=prompt, schema=schema, fallback=fallback)
        except Exception as e:
            logger.error(f"Call to LLM didn't go through: {e}")
            return fallback

    if settings.gemini_api_key:
        try:
            return _generate_gemini(prompt=prompt, schema=schema, fallback=fallback)
        except Exception as e:
            logger.error(f"Call to LLM didn't go through: {e}")
            return fallback

    logger.error("Call to LLM didn't go through: No API keys configured.")
    return fallback


def _generate_openai(
    *,
    prompt: str,
    schema: type[SchemaT],
    fallback: SchemaT,
) -> SchemaT:
    client = OpenAI(api_key=settings.openai_api_key)
    completion = client.chat.completions.parse(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": "You return only structured data that matches the requested schema.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format=schema,
    )

    parsed = completion.choices[0].message.parsed
    if parsed is None:
        return fallback
    return parsed


def _generate_gemini(
    *,
    prompt: str,
    schema: type[SchemaT],
    fallback: SchemaT,
) -> SchemaT:
    schema_text = json.dumps(schema.model_json_schema(), indent=2)
    gemini_prompt = f"""
Return only valid JSON matching this JSON schema. Do not wrap it in markdown.

JSON schema:
{schema_text}

Task:
{prompt}
"""
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    max_retries = 10
    delay = 2.0
    for attempt in range(max_retries):
        response = requests.post(
            url,
            params={"key": settings.gemini_api_key},
            json={
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": gemini_prompt}],
                    }
                ],
                "generationConfig": {
                    "temperature": 0.3,
                    "responseMimeType": "application/json",
                    "responseSchema": schema.model_json_schema(),
                },
                "safetySettings": [
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
                ],
            },
            timeout=45,
        )
        if response.status_code in (429, 500, 502, 503, 504):
            logger.warning(f"Gemini API returned status {response.status_code}. Retrying in {delay}s...")
            time.sleep(delay)
            delay = min(delay * 2, 15.0)
            continue
        break
    response.raise_for_status()
    payload = response.json()
    
    candidates = payload.get("candidates", [])
    if not candidates:
        logger.error(f"Gemini API returned no candidates. Full payload: {payload}")
        if "promptFeedback" in payload:
            logger.error(f"Prompt feedback: {payload['promptFeedback']}")
        raise ValueError("Gemini API returned no candidates (possibly blocked).")
        
    first_candidate = candidates[0]
    finish_reason = first_candidate.get("finishReason", "STOP")
    if finish_reason not in ("STOP", "MAX_TOKENS"):
        logger.error(f"Gemini generation stopped unexpectedly. Finish reason: {finish_reason}. Candidate: {first_candidate}")
        raise ValueError(f"Gemini generation stopped unexpectedly with reason: {finish_reason}")
        
    content = first_candidate.get("content", {})
    parts = content.get("parts", [])
    if not parts or "text" not in parts[0]:
        logger.error(f"Gemini response candidate does not contain text. Candidate: {first_candidate}")
        raise ValueError("Gemini response candidate does not contain text.")
        
    text = parts[0]["text"]
    return schema.model_validate_json(_extract_json(text))


def _extract_json(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        match = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL)
        if match:
            return match.group(1).strip()
    return stripped
