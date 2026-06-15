const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function readError(response: Response, fallback: string) {
  let detail = fallback;

  try {
    const body = await response.json();
    detail =
      typeof body.detail === "string"
        ? body.detail
        : JSON.stringify(body.detail ?? body);
  } catch {
    detail = await response.text();
  }

  return new Error(detail || fallback);
}

export type DebateResponse = {
  session_id: string;
  topic: string;
  context_source: string;
  context: Array<{ id: string; title: string; text: string; source: string }>;
  research: {
    summary: string;
    key_facts: string[];
    strongest_supporting_evidence: string[];
    strongest_opposing_evidence: string[];
    unresolved_uncertainties: string[];
    evidence_quality_assessment: string;
    retrieval_limitations: string[];
    factual_claims: string[];
    interpretive_claims: string[];
    source_types: string[];
    context_ids: string[];
  };
  rounds: Array<{
    round_number: number;
    pro: Argument;
    con: Argument;
    critique: Critique;
  }>;
  critic: Critique;
  pro: Argument;
  con: Argument;
  verdict: {
    winner: string;
    confidence: number;
    reasoning: string;
    evidence_quality: string;
    logical_consistency: string;
    factual_correctness: string;
    rebuttal_strength: string;
    limitations: string[];
  };
};

type Argument = {
  position: string;
  summary: string;
  responding_to: string;
  dismantled_core_premise: string;
  claims: string[];
  counterargument: string;
  confidence: number;
  confidence_reasoning: string;
  new_angle: string;
  unsupported_opponent_claims: string[];
  context_ids: string[];
};

type Critique = {
  summary: string;
  pro_issues: string[];
  con_issues: string[];
  missing_rebuttals: string[];
  logical_flaws: string[];
  unsupported_claims: string[];
  contradictions: string[];
  repeated_reasoning: string[];
  generic_arguments: string[];
  not_grounded_claims: string[];
  strongest_unresolved_issue: string;
  confidence_adjustments: string[];
  weak_rebuttals: string[];
  revision_instructions: string[];
};

export async function login(email: string, password: string) {
  const response = await fetch(`${API_BASE_URL}/api/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    throw await readError(response, "Login failed");
  }

  return response.json();
}

export async function signup(name: string, email: string, password: string) {
  const response = await fetch(`${API_BASE_URL}/api/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });

  if (!response.ok) {
    throw await readError(response, "Signup failed");
  }

  return response.json();
}

export async function getHome(token: string) {
  const response = await fetch(`${API_BASE_URL}/api/home`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    throw await readError(response, "Unable to load home");
  }

  return response.json();
}

export async function runDebate(
  token: string,
  topic: string,
  onEvent: (event: any) => void,
  sessionId?: string,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/debate`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ topic, session_id: sessionId }),
  });

  if (!response.ok) {
    throw await readError(response, "Debate failed");
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("No response stream available.");
  }

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed) {
        try {
          const parsed = JSON.parse(trimmed);
          onEvent(parsed);
        } catch (e) {
          console.error("Failed to parse stream line:", trimmed, e);
        }
      }
    }
  }

  if (buffer.trim()) {
    try {
      const parsed = JSON.parse(buffer.trim());
      onEvent(parsed);
    } catch (e) {
      console.error("Failed to parse final stream line:", buffer, e);
    }
  }
}
