from uuid import uuid4
import logging

from langsmith import traceable

from app.agents.con_agent import run_con_agent
from app.agents.critic_agent import run_critic_agent
from app.agents.judge_agent import run_judge_agent
from app.agents.pro_agent import run_pro_agent
from app.agents.research_agent import run_research_agent
from app.schemas import Argument, DebateMemory, DebateRound
from app.config import settings
from app.services.retrieval import get_context
from app.services.guardrails_service import verify_grounding

logger = logging.getLogger(__name__)

GUARDRAILS_MAX_RETRIES = 2


def compress_debate_memory(rounds: list[DebateRound]) -> DebateMemory:
    if not rounds:
        return DebateMemory()

    latest = rounds[-1]
    return DebateMemory(
        strongest_unresolved_issue=latest.critique.strongest_unresolved_issue
        or latest.critique.summary,
        strongest_pro_claim=latest.pro.claims[0] if latest.pro.claims else latest.pro.summary,
        strongest_con_claim=latest.con.claims[0] if latest.con.claims else latest.con.summary,
        critic_unresolved_concerns=[
            *latest.critique.unsupported_claims[:2],
            *latest.critique.missing_rebuttals[:2],
            *latest.critique.not_grounded_claims[:2],
        ],
    )


def _run_agent_with_guardrails(
    agent_fn,
    agent_label: str,
    fallback: Argument,
    context_chunks: list[dict[str, str]],
    **agent_kwargs,
) -> Argument:
    """
    Run an agent function, then verify grounding via NeMo Guardrails.
    If the guardrails check fails, retry up to GUARDRAILS_MAX_RETRIES times.
    If all retries fail, return the fallback argument.
    """
    for attempt in range(1, GUARDRAILS_MAX_RETRIES + 2):  # 1 initial + 2 retries = 3 total
        result = agent_fn(**agent_kwargs)

        all_grounded, failed_claims = verify_grounding(context_chunks, result.claims)

        if all_grounded:
            if attempt > 1:
                logger.info(
                    "Guardrails [%s]: Passed on retry attempt %d.",
                    agent_label, attempt,
                )
            return result

        if attempt <= GUARDRAILS_MAX_RETRIES:
            logger.warning(
                "Guardrails [%s]: %d claims failed grounding (attempt %d/%d). "
                "Retrying agent generation... Failed claims: %s",
                agent_label, len(failed_claims), attempt,
                GUARDRAILS_MAX_RETRIES + 1,
                [c[:80] for c in failed_claims],
            )
        else:
            logger.error(
                "Guardrails [%s]: Grounding check failed after %d attempts. "
                "Returning fallback. Failed claims: %s",
                agent_label, GUARDRAILS_MAX_RETRIES + 1,
                [c[:80] for c in failed_claims],
            )
            return fallback

    # Should never reach here, but safety net
    return fallback


@traceable(name="run_debate_stream")
def run_debate_stream(topic: str, session_id: str | None, force_refresh: bool = False):
    resolved_session_id = session_id or str(uuid4())
    context_source, context = get_context(topic, session_id, force_refresh)
    
    yield {
        "event": "context_retrieved",
        "context_source": context_source,
        "context": context,
        "session_id": resolved_session_id
    }
    
    research = run_research_agent(topic, context)
    yield {
        "event": "research_completed",
        "research": research.model_dump()
    }
    
    rounds: list[DebateRound] = []
    previous_con = None
    previous_critique = None
    
    for round_number in range(1, settings.debate_max_rounds + 1):
        debate_state_summary = compress_debate_memory(rounds)

        # ── Pro Agent with Guardrails ──────────────────────────────────────
        pro_kwargs = dict(
            topic=topic,
            research=research.model_dump(),
            round_number=round_number,
            opponent_latest=previous_con.model_dump() if previous_con else None,
            critic_feedback=previous_critique.model_dump() if previous_critique else None,
            debate_state_summary=debate_state_summary.model_dump(),
        )
        pro_fallback = Argument(
            position="for",
            summary=f"The strongest case for '{topic}' is that its benefits can outweigh the tradeoffs when implemented carefully.",
            responding_to="Guardrails fallback: unable to generate grounded argument.",
            dismantled_core_premise="Guardrails fallback: unable to dismantle premise.",
            claims=[
                "Guardrails rejected all generated claims as ungrounded in the retrieved evidence.",
                "This fallback indicates the agent could not produce verifiable arguments.",
            ],
            counterargument="The opposing side's claims also require grounding verification.",
            confidence=0.1,
            confidence_reasoning="Extremely low confidence: guardrails rejected all generation attempts.",
            new_angle="Agent must be re-run with better retrieved context.",
            context_ids=[],
        )
        pro = _run_agent_with_guardrails(
            agent_fn=run_pro_agent,
            agent_label=f"Pro R{round_number}",
            fallback=pro_fallback,
            context_chunks=context,
            **pro_kwargs,
        )
        yield {
            "event": "round_pro_completed",
            "round_number": round_number,
            "pro": pro.model_dump()
        }
        
        # ── Con Agent with Guardrails ──────────────────────────────────────
        con_kwargs = dict(
            topic=topic,
            research=research.model_dump(),
            round_number=round_number,
            opponent_latest=pro.model_dump(),
            critic_feedback=previous_critique.model_dump() if previous_critique else None,
            debate_state_summary=debate_state_summary.model_dump(),
        )
        con_fallback = Argument(
            position="against",
            summary=f"The strongest case against '{topic}' is that the costs, unknowns, or failure modes may be underestimated.",
            responding_to="Guardrails fallback: unable to generate grounded argument.",
            dismantled_core_premise="Guardrails fallback: unable to dismantle premise.",
            claims=[
                "Guardrails rejected all generated claims as ungrounded in the retrieved evidence.",
                "This fallback indicates the agent could not produce verifiable arguments.",
            ],
            counterargument="The pro side's claims also require grounding verification.",
            confidence=0.1,
            confidence_reasoning="Extremely low confidence: guardrails rejected all generation attempts.",
            new_angle="Agent must be re-run with better retrieved context.",
            context_ids=[],
        )
        con = _run_agent_with_guardrails(
            agent_fn=run_con_agent,
            agent_label=f"Con R{round_number}",
            fallback=con_fallback,
            context_chunks=context,
            **con_kwargs,
        )
        yield {
            "event": "round_con_completed",
            "round_number": round_number,
            "con": con.model_dump()
        }
        
        # ── Critic Agent (no guardrails needed — it audits, not claims) ────
        critique = run_critic_agent(
            topic=topic,
            round_number=round_number,
            pro=pro,
            con=con,
            research=research.model_dump(),
            debate_state_summary=debate_state_summary.model_dump(),
        )
        yield {
            "event": "round_critic_completed",
            "round_number": round_number,
            "critique": critique.model_dump()
        }
        
        debate_round = DebateRound(
            round_number=round_number,
            pro=pro,
            con=con,
            critique=critique,
        )
        rounds.append(debate_round)
        previous_con = con
        previous_critique = critique
        
    # ── Judge Agent (no guardrails — it evaluates, not claims) ────
    verdict = run_judge_agent(
        topic=topic,
        research=research,
        rounds=rounds,
    )
    yield {
        "event": "verdict_completed",
        "verdict": verdict.model_dump()
    }
