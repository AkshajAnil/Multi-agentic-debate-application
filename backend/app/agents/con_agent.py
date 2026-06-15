from langsmith import traceable
from app.schemas import Argument
from app.services.llm import generate_structured
from app.services.prompt_engine import render_prompt


def _research_context_ids(research: object) -> list[str]:
    if isinstance(research, dict):
        context_ids = research.get("context_ids", [])
        if isinstance(context_ids, list):
            return [str(item) for item in context_ids]
    return []


@traceable(name="run_con_agent")
def run_con_agent(
    *,
    topic: str,
    research: object,
    round_number: int,
    opponent_latest: object | None = None,
    critic_feedback: object | None = None,
    debate_state_summary: object | None = None,
) -> Argument:
    context_ids = _research_context_ids(research)
    fallback = Argument(
        position="against",
        summary=f"The strongest case against '{topic}' is that the costs, unknowns, or failure modes may be underestimated.",
        responding_to="Fallback mode responds to the pro side's assumed benefit claim.",
        dismantled_core_premise="Fallback mode cannot dismantle the premise.",
        claims=[
            "The proposal may depend on assumptions that are not yet proven.",
            "Operational, ethical, or financial risks could outweigh the upside.",
            "Weak retrieval context should not be treated as enough for a confident decision.",
        ],
        counterargument="The pro side may confuse plausible benefits with proven outcomes.",
        confidence=0.6,
        confidence_reasoning="Confidence is limited because retrieval grounding is weak in fallback mode.",
        new_angle="Supervision, reliability review, and integration costs may reduce net gains.",
        context_ids=context_ids,
    )
    prompt = render_prompt(
        "con_agent.txt",
        topic=topic,
        research=research,
        round_number=round_number,
        opponent_latest=opponent_latest or {},
        critic_feedback=critic_feedback or {},
        debate_state_summary=debate_state_summary or {},
    )
    return generate_structured(prompt=prompt, schema=Argument, fallback=fallback)
