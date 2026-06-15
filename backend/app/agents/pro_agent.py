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


@traceable(name="run_pro_agent")
def run_pro_agent(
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
        position="for",
        summary=f"The strongest case for '{topic}' is that its benefits can outweigh the tradeoffs when implemented carefully.",
        responding_to="Fallback mode has no opponent claim to attack yet.",
        dismantled_core_premise="Fallback mode cannot dismantle the premise.",
        claims=[
            "The proposal can create measurable upside if scoped well.",
            "Retrieved context should be used to reduce uncertainty before rollout.",
            "Risks are manageable with monitoring, guardrails, and iteration.",
        ],
        counterargument="The opposing side may overstate uncertainty while underweighting practical mitigation.",
        confidence=0.62,
        confidence_reasoning="Confidence is limited because retrieval grounding is weak in fallback mode.",
        new_angle="Operational feasibility and governance overhead should be compared against expected productivity gains.",
        context_ids=context_ids,
    )
    prompt = render_prompt(
        "pro_agent.txt",
        topic=topic,
        research=research,
        round_number=round_number,
        opponent_latest=opponent_latest or {},
        critic_feedback=critic_feedback or {},
        debate_state_summary=debate_state_summary or {},
    )
    return generate_structured(prompt=prompt, schema=Argument, fallback=fallback)
