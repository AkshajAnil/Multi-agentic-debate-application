from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, str]


class SignupRequest(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    password: str = Field(min_length=1)


class HomeResponse(BaseModel):
    app_name: str
    user: dict[str, str]
    active_sessions: list[dict[str, str]]


class DebateRequest(BaseModel):
    topic: str = Field(min_length=3)
    session_id: str | None = None
    force_refresh: bool = False


class ResearchBrief(BaseModel):
    summary: str
    key_facts: list[str]
    strongest_supporting_evidence: list[str] = []
    strongest_opposing_evidence: list[str] = []
    unresolved_uncertainties: list[str] = []
    evidence_quality_assessment: str = ""
    retrieval_limitations: list[str] = []
    factual_claims: list[str] = []
    interpretive_claims: list[str] = []
    source_types: list[str] = []
    context_ids: list[str] = []


class Argument(BaseModel):
    position: str
    summary: str
    responding_to: str
    dismantled_core_premise: str
    claims: list[str]
    counterargument: str
    confidence: float = Field(ge=0, le=1)
    confidence_reasoning: str
    new_angle: str
    unsupported_opponent_claims: list[str] = []
    context_ids: list[str] = []


class Critique(BaseModel):
    summary: str
    pro_issues: list[str] = []
    con_issues: list[str] = []
    missing_rebuttals: list[str] = []
    logical_flaws: list[str] = []
    unsupported_claims: list[str] = []
    contradictions: list[str] = []
    repeated_reasoning: list[str] = []
    generic_arguments: list[str] = []
    not_grounded_claims: list[str] = []
    strongest_unresolved_issue: str = ""
    confidence_adjustments: list[str] = []
    weak_rebuttals: list[str] = []
    revision_instructions: list[str] = []


class DebateMemory(BaseModel):
    strongest_unresolved_issue: str = ""
    strongest_pro_claim: str = ""
    strongest_con_claim: str = ""
    critic_unresolved_concerns: list[str] = []


class DebateRound(BaseModel):
    round_number: int
    pro: Argument
    con: Argument
    critique: Critique


class Verdict(BaseModel):
    winner: str
    confidence: float = Field(ge=0, le=1)
    reasoning: str
    evidence_quality: str = ""
    logical_consistency: str = ""
    factual_correctness: str = ""
    rebuttal_strength: str = ""
    limitations: list[str] = []
    resolution_steps: list[str] = []


class DebateResponse(BaseModel):
    session_id: str
    topic: str
    context_source: str
    context: list[dict[str, str]]
    research: ResearchBrief
    rounds: list[DebateRound]
    critic: Critique
    pro: Argument
    con: Argument
    verdict: Verdict
