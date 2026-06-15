from langsmith import traceable
from app.schemas import Argument, Critique
from app.services.llm import generate_structured
from app.services.prompt_engine import render_prompt


@traceable(name="run_critic_agent")
def run_critic_agent(
    *,
    topic: str,
    round_number: int,
    pro: Argument,
    con: Argument,
    research: object,
    debate_state_summary: object,
) -> Critique:
    fallback = Critique(
        summary=f"Round {round_number} needs tighter support and clearer rebuttals.",
        pro_issues=[
            "The pro side should replace broad benefit language with specific operational implications.",
        ],
        con_issues=[
            "The con side should specify which implementation risk is most decisive.",
        ],
        missing_rebuttals=[
            "Both sides should name the opponent claim they are answering.",
        ],
        logical_flaws=[
            "Both sides should distinguish proven claims from plausible projections.",
        ],
        unsupported_claims=[
            "Any broad factual claim should cite Research brief context IDs.",
        ],
        contradictions=[],
        repeated_reasoning=[],
        generic_arguments=[
            "Avoid generic statements about benefits, risks, and careful implementation.",
        ],
        not_grounded_claims=[],
        strongest_unresolved_issue="Whether the strongest claimed benefit survives operational and governance costs.",
        confidence_adjustments=[
            "Lower confidence when retrieval context is weak or claims lack context IDs.",
        ],
        weak_rebuttals=[
            "Each side should respond directly to the opponent's latest claim.",
        ],
        revision_instructions=[
            "Address the opponent's strongest point directly.",
            "Remove or qualify claims not supported by the Research brief.",
            "State confidence based on evidence strength.",
        ],
    )
    prompt = render_prompt(
        "critic_agent.txt",
        topic=topic,
        round_number=round_number,
        research=research,
        pro_argument=pro.model_dump(),
        con_argument=con.model_dump(),
        debate_state_summary=debate_state_summary,
    )
    return generate_structured(prompt=prompt, schema=Critique, fallback=fallback)
