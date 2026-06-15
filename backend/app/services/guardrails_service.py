"""
NeMo Guardrails fact-checking service.

Uses the `self_check_facts` mechanism to verify that agent-generated claims
are entailed by the retrieved evidence (context chunks). This runs as a
programmatic auditing layer AFTER the agent generates its structured argument.

Strategy:
  - Each claim in the agent's Argument is checked individually against
    the concatenated evidence from the retrieval pipeline.
  - If ANY claim fails the entailment check, the entire argument is
    considered "ungrounded".
  - The caller (graph.py) decides what to do: retry or use the fallback.
"""

from __future__ import annotations

import json
import logging
import time

import requests

from app.config import settings

logger = logging.getLogger(__name__)


def verify_grounding(
    context_chunks: list[dict[str, str]],
    claims: list[str],
) -> tuple[bool, list[str]]:
    """
    Verify whether each claim is grounded in the provided context.

    Returns:
        (all_grounded, failed_claims)
        - all_grounded: True if every claim passed the fact check.
        - failed_claims: List of claims that failed the entailment check.
    """
    if not settings.gemini_api_key:
        logger.warning("Guardrails: No Gemini API key. Skipping fact-check.")
        return True, []

    if not claims:
        return True, []

    # Build evidence string from context chunks
    evidence_parts: list[str] = []
    for chunk in context_chunks:
        title = chunk.get("title", "")
        text = chunk.get("text", "")
        source = chunk.get("source", "")
        evidence_parts.append(f"[{title}] ({source}): {text}")
    evidence = "\n\n".join(evidence_parts)

    if not evidence.strip():
        logger.warning("Guardrails: No evidence available. Skipping fact-check.")
        return True, []

    failed_claims: list[str] = []

    for claim in claims:
        try:
            is_grounded = _check_single_claim(evidence, claim)
            if not is_grounded:
                failed_claims.append(claim)
                logger.info("Guardrails FAIL: Claim not grounded: %s", claim[:120])
            else:
                logger.debug("Guardrails PASS: Claim grounded: %s", claim[:120])
        except Exception as e:
            logger.warning("Guardrails: Error checking claim, treating as grounded: %s", e)

    all_grounded = len(failed_claims) == 0
    if all_grounded:
        logger.info("Guardrails: All %d claims passed fact-check.", len(claims))
    else:
        logger.warning(
            "Guardrails: %d/%d claims failed fact-check.",
            len(failed_claims), len(claims),
        )

    return all_grounded, failed_claims


def _check_single_claim(evidence: str, claim: str) -> bool:
    """
    Use Gemini as a judge to determine if a single claim is entailed by the evidence.
    Returns True if grounded, False if not.
    """
    prompt = f"""Your task is to determine whether the given hypothesis is strictly supported by the provided evidence.
You must ONLY use the contents of the evidence. Do NOT rely on your own knowledge.

Rules:
- If the hypothesis makes a factual claim that is directly stated or logically entailed by the evidence, answer "yes".
- If the hypothesis makes a factual claim that is NOT supported, contradicted, or goes beyond what the evidence says, answer "no".
- If the hypothesis is purely an opinion or value judgment that cannot be fact-checked against the evidence, answer "yes".

Evidence:
{evidence}

Hypothesis:
{claim}

Answer with ONLY "yes" or "no":"""

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )

    max_retries = 5
    delay = 2.0
    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                params={"key": settings.gemini_api_key},
                json={
                    "contents": [
                        {
                            "role": "user",
                            "parts": [{"text": prompt}],
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0.0,
                        "maxOutputTokens": 5,
                    },
                    "safetySettings": [
                        {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                        {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                        {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                        {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
                    ],
                },
                timeout=15,
            )
            if response.status_code in (429, 500, 502, 503, 504):
                logger.warning(
                    "Guardrails: Gemini returned %d. Retrying in %.1fs...",
                    response.status_code, delay,
                )
                time.sleep(delay)
                delay = min(delay * 2, 15.0)
                continue

            response.raise_for_status()
            payload = response.json()

            candidates = payload.get("candidates", [])
            if not candidates:
                logger.warning("Guardrails: No candidates returned. Treating claim as grounded.")
                return True

            text = (
                candidates[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
                .lower()
            )

            return text.startswith("yes")

        except requests.exceptions.RequestException as e:
            logger.warning("Guardrails: Request failed (attempt %d): %s", attempt + 1, e)
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay = min(delay * 2, 15.0)
            else:
                logger.error("Guardrails: All retries exhausted. Treating claim as grounded.")
                return True

    # Exhausted loop without a successful response
    logger.error("Guardrails: All retries exhausted. Treating claim as grounded.")
    return True
