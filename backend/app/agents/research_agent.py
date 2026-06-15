from langsmith import traceable
from app.schemas import ResearchBrief
from app.services.llm import generate_structured
from app.services.prompt_engine import render_prompt


@traceable(name="run_research_agent")
def run_research_agent(topic: str, context: list[dict[str, str]]) -> ResearchBrief:
    context_ids = [item["id"] for item in context]
    fallback = ResearchBrief(
        summary=f"Research context was gathered for '{topic}', but the app is currently using local fallback retrieval.",
        key_facts=[
            "A debate should distinguish factual claims from reasoning claims.",
            "Retrieved context should ground both pro and con arguments.",
            "The critic should audit reasoning quality, not gather new facts.",
        ],
        source_types=sorted({item.get("source", "unknown") for item in context}),
        context_ids=context_ids,
    )
    prompt = render_prompt(
        "research_agent.txt",
        topic=topic,
        retrieved_context=context,
    )
    return generate_structured(prompt=prompt, schema=ResearchBrief, fallback=fallback)
