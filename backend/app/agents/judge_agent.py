from langsmith import traceable
from app.schemas import DebateRound, ResearchBrief, Verdict
from app.services.llm import generate_structured
from app.services.prompt_engine import render_prompt


@traceable(name="run_judge_agent")
def run_judge_agent(
    *,
    topic: str,
    research: ResearchBrief,
    rounds: list[DebateRound],
) -> Verdict:
    fallback = Verdict(
        winner="mixed",
        confidence=0.62,
        reasoning=(
            f"For '{topic}', both sides raise plausible points. The final verdict is mixed "
            "until stronger retrieval evidence and model-generated analysis are connected."
        ),
        evidence_quality="Limited in local fallback mode.",
        logical_consistency="Both sides are coherent but not deeply tested without real model calls.",
        factual_correctness="No unsupported factual claims were verified in fallback mode.",
        rebuttal_strength="Rebuttals are basic in fallback mode.",
        limitations=[
            "External LLM calls may be unavailable.",
            "Tavily and Pinecone integrations are still represented as service boundaries.",
        ],
        resolution_steps=[
            "Establish active external API connections to live model endpoints.",
            "Gather fresh, dynamically scraped Tavily search context.",
            "Verify complete agent orchestration flow in non-fallback execution.",
        ],
    )
    prompt = render_prompt(
        "judge_agent.txt",
        topic=topic,
        research=research.model_dump(),
        rounds=[round_item.model_dump() for round_item in rounds],
    )
    return generate_structured(prompt=prompt, schema=Verdict, fallback=fallback)
