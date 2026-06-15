"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { runDebate } from "@/lib/api";

function contextSourceLabel(source: string): { label: string; color: string; icon: string } {
  switch (source) {
    case "pinecone_rag":
      return { label: "Pinecone RAG (via Tavily)", color: "#a78bfa", icon: "🧠" };
    case "pinecone_stale":
      return { label: "Pinecone (cached vectors)", color: "#c084fc", icon: "🗄️" };
    case "tavily_direct":
      return { label: "Tavily Direct (Pinecone unavailable)", color: "#f59e0b", icon: "⚠️" };
    case "redis_context":
      return { label: "Redis Cache", color: "#fbbf24", icon: "⚡" };
    default:
      return { label: source.replace(/_/g, " ").toUpperCase(), color: "#9ca3af", icon: "📦" };
  }
}

export default function DebatePage() {
  const [token, setToken] = useState("");
  const [topic, setTopic] = useState("Should AI agents be used for business decisions?");
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [result, setResult] = useState<any | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [liveStatus, setLiveStatus] = useState("");

  const router = useRouter();

  useEffect(() => {
    const t = localStorage.getItem("access_token");
    if (t) {
      setToken(t);
    } else {
      setToken("");
    }
  }, []);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);
    setResult(null);
    setLiveStatus("Initializing Arena...");

    // Clear active session ID if starting a new topic to prevent cache pollution and ensure a fresh query
    let activeSessionId = sessionId;
    if (result && result.topic !== topic) {
      activeSessionId = undefined;
      setSessionId(undefined);
    }

    try {
      let currentResult: any = {
        topic: topic,
        context_source: "mock_local",
        context: [],
        research: null,
        rounds: [],
        pro: null,
        con: null,
        critic: null,
        verdict: null,
      };

      await runDebate(
        token,
        topic,
        (data) => {
          const { event: eventType } = data;
          if (eventType === "context_retrieved") {
            currentResult.session_id = data.session_id;
            currentResult.context_source = data.context_source;
            currentResult.context = data.context;
            setSessionId(data.session_id);
            setLiveStatus("Context retrieved. Launching Research Agent...");
          } else if (eventType === "research_completed") {
            currentResult.research = data.research;
            setLiveStatus("Research completed. Starting Round 1 Debate...");
          } else if (eventType === "round_pro_completed") {
            const roundNum = data.round_number;
            currentResult.pro = data.pro;
            let round = currentResult.rounds.find((r: any) => r.round_number === roundNum);
            if (!round) {
              round = { round_number: roundNum, pro: data.pro, con: null, critique: null };
              currentResult.rounds.push(round);
            } else {
              round.pro = data.pro;
            }
            setLiveStatus(`Round ${roundNum}: Pro Agent finished argument. Awaiting Con Agent...`);
          } else if (eventType === "round_con_completed") {
            const roundNum = data.round_number;
            currentResult.con = data.con;
            let round = currentResult.rounds.find((r: any) => r.round_number === roundNum);
            if (!round) {
              round = { round_number: roundNum, pro: null, con: data.con, critique: null };
              currentResult.rounds.push(round);
            } else {
              round.con = data.con;
            }
            setLiveStatus(`Round ${roundNum}: Con Agent finished argument. Launching behind-the-scenes Critic audit...`);
          } else if (eventType === "round_critic_completed") {
            const roundNum = data.round_number;
            currentResult.critic = data.critique;
            let round = currentResult.rounds.find((r: any) => r.round_number === roundNum);
            if (!round) {
              round = { round_number: roundNum, pro: null, con: null, critique: data.critique };
              currentResult.rounds.push(round);
            } else {
              round.critique = data.critique;
            }
            setLiveStatus(`Round ${roundNum}: Critic audit finished. Starting next round...`);
          } else if (eventType === "verdict_completed") {
            currentResult.verdict = data.verdict;
            setLiveStatus("Debate concluded! Judge has returned final verdict.");
          }

          // Trigger state update
          setResult({ ...currentResult });
        },
        activeSessionId
      );
    } catch {
      setError("Could not run debate. Make sure the FastAPI server is running and you are logged in.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <Link href="/" className="brand">Debate.AI</Link>
          <div className="muted" style={{ fontSize: '12px', marginTop: '4px' }}>
            Active Session: <code style={{ color: 'var(--accent)', background: 'rgba(255,255,255,0.05)', padding: '2px 6px', borderRadius: '4px' }}>{sessionId ?? "none (new)"}</code>
          </div>
        </div>
        <nav className="nav">
          <Link className="button" href="/">
            Home
          </Link>
          {!token ? (
            <Link className="button primary" href="/login">
              Login
            </Link>
          ) : (
            <button className="button" onClick={() => {
              localStorage.removeItem("access_token");
              setToken("");
            }}>Logout</button>
          )}
        </nav>
      </header>

      <section className="layout">
        {/* Input panel / Arena Controls */}
        <form className="panel form" onSubmit={onSubmit} style={{ maxWidth: 'none', width: '100%', gap: '20px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <span className="badge judge" style={{ width: 'fit-content' }}>ARENA CONTROLLER</span>
            <h2 style={{ margin: 0 }}>Launch Adversarial Debate</h2>
            <p className="muted" style={{ margin: 0 }}>Input a controversial topic or proposal. The orchestrator will retrieve grounding facts and stream the debate rounds live.</p>
          </div>

          <label className="field">
            Debate Topic / Proposition
            <textarea
              rows={3}
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              placeholder="e.g. Should remote work remain the default standard for technology companies?"
              required
            />
          </label>

          {error ? <p className="error">{error}</p> : null}

          <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
            <button className="button primary" disabled={loading || !token} type="submit" style={{ minWidth: '180px' }}>
              {loading ? "Running Debate Engine..." : "Initialize Debate Arena"}
            </button>
            {!token ? (
              <span className="muted" style={{ fontSize: '13px', color: 'var(--danger)' }}>
                ⚠ You must <Link href="/login" style={{ textDecoration: 'underline', color: 'var(--danger)', fontWeight: 'bold' }}>Login</Link> first to authenticate.
              </span>
            ) : null}
          </div>
        </form>

        {/* Loading / Live Status Spinner */}
        {loading ? (
          <div className="panel" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '40px 20px', gap: '16px', background: 'rgba(139, 92, 246, 0.03)', border: '1px dashed var(--accent)' }}>
            <div style={{
              width: '32px',
              height: '32px',
              border: '3px solid rgba(139, 92, 246, 0.1)',
              borderTopColor: 'var(--accent)',
              borderRadius: '50%',
              animation: 'spin 1s linear infinite'
            }} />
            <h3 style={{ margin: 0, fontFamily: 'var(--font-display)', color: 'var(--accent)' }}>{liveStatus}</h3>
            <p className="muted" style={{ margin: 0, fontSize: '13px', textAlign: 'center' }}>
              Rounds are streaming directly below in real time. Please keep this tab open.
            </p>
            <style jsx global>{`
              @keyframes spin {
                to { transform: rotate(360deg); }
              }
            `}</style>
          </div>
        ) : null}

        {/* Debate Output Arena */}
        {result ? (
          <>
            {/* 1. Final Verdict Panel (Only displays when verdict completed) */}
            {result.verdict ? (
              <div className="panel judge-panel" style={{ display: 'grid', gap: '20px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
                  <div>
                    <span className="badge judge" style={{ marginBottom: '8px' }}>Final Adjudication</span>
                    <h2 style={{ fontSize: '28px', margin: 0 }}>The Judicial Verdict</h2>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '24px', fontWeight: '800', fontFamily: 'var(--font-display)', color: 'var(--judge-color)' }}>
                      WINNER: {result.verdict.winner.toUpperCase()}
                    </div>
                    <span className="muted">Confidence: {Math.round(result.verdict.confidence * 100)}%</span>
                  </div>
                </div>

                <div style={{ borderLeft: '3px solid var(--judge-color)', paddingLeft: '16px', margin: '8px 0' }}>
                  <h4 style={{ margin: '0 0 6px', color: 'var(--ink)' }}>Decision Reasoning & Balance</h4>
                  <p style={{ margin: 0, fontSize: '15px', lineHeight: '1.6', color: '#e5e7eb' }}>{result.verdict.reasoning}</p>
                </div>

                {result.verdict.resolution_steps && result.verdict.resolution_steps.length > 0 ? (
                  <div style={{ background: 'rgba(255, 255, 255, 0.02)', border: '1px dashed var(--line)', borderRadius: '8px', padding: '16px', margin: '8px 0' }}>
                    <h4 style={{ margin: '0 0 10px', color: 'var(--accent)', display: 'flex', alignItems: 'center', gap: '8px', fontSize: '14px', letterSpacing: '0.05em' }}>
                      <span>🚀</span> PATH TO RESOLUTION / OVERCOMING IMPASSE
                    </h4>
                    <ol style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '8px' }}>
                      {result.verdict.resolution_steps.map((step: string, idx: number) => (
                        <li key={idx} style={{ fontSize: '14px', lineHeight: '1.5', color: '#d1d5db' }}>
                          {step}
                        </li>
                      ))}
                    </ol>
                  </div>
                ) : null}

                <div className="metric-grid">
                  <p>
                    <strong>Evidence Quality</strong>
                    <br />
                    <span style={{ fontSize: '14px', color: 'var(--ink)', fontWeight: '600' }}>
                      {result.verdict.evidence_quality || "Not specified"}
                    </span>
                  </p>
                  <p>
                    <strong>Logical Consistency</strong>
                    <br />
                    <span style={{ fontSize: '14px', color: 'var(--ink)', fontWeight: '600' }}>
                      {result.verdict.logical_consistency || "Not specified"}
                    </span>
                  </p>
                  <p>
                    <strong>Factual Correctness</strong>
                    <br />
                    <span style={{ fontSize: '14px', color: 'var(--ink)', fontWeight: '600' }}>
                      {result.verdict.factual_correctness || "Not specified"}
                    </span>
                  </p>
                  <p>
                    <strong>Rebuttal Strength</strong>
                    <br />
                    <span style={{ fontSize: '14px', color: 'var(--ink)', fontWeight: '600' }}>
                      {result.verdict.rebuttal_strength || "Not specified"}
                    </span>
                  </p>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--line)', paddingTop: '16px', fontSize: '12px' }} className="muted">
                  <span>Context Source: {(() => { const s = contextSourceLabel(result.context_source); return <strong style={{ color: s.color }}>{s.icon} {s.label}</strong>; })()}</span>
                  <span>Session ID: {result.session_id}</span>
                </div>
              </div>
            ) : null}

            {/* 2. Research Briefing Panel (Only displays when research completed) */}
            {result.research ? (
              <div className="panel critic-panel">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                  <div>
                    <span className="badge critic" style={{ marginBottom: '6px' }}>Factual Grounding Layer</span>
                    <h2 style={{ margin: 0 }}>Research & Evidence Briefing</h2>
                  </div>
                </div>
                
                <p style={{ fontSize: '15px', lineHeight: '1.6', color: '#e5e7eb', marginBottom: '16px' }}>
                  {result.research.summary}
                </p>

                <div className="grid two" style={{ gap: '16px' }}>
                  <div>
                    <h4 style={{ color: 'var(--pro-color)', margin: '0 0 10px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                      ✔ Confirmed Support Claims
                    </h4>
                    <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '8px' }} className="muted">
                      {result.research.key_facts.map((fact: string) => (
                        <li key={fact} style={{ color: '#d1d5db' }}>{fact}</li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <h4 style={{ color: 'var(--critic-color)', margin: '0 0 10px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                      ⚠ Unresolved Uncertainties
                    </h4>
                    {result.research.unresolved_uncertainties && result.research.unresolved_uncertainties.length > 0 ? (
                      <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '8px' }} className="muted">
                        {result.research.unresolved_uncertainties.map((item: string) => (
                          <li key={item} style={{ color: '#d1d5db' }}>{item}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="muted" style={{ fontStyle: 'italic', margin: 0 }}>No critical uncertainties identified during pre-retrieval.</p>
                    )}
                  </div>
                </div>
              </div>
            ) : null}

            {/* 3. Refined Final Arguments (Displays side-by-side when final round finishes) */}
            {result.pro && result.con && !loading ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '12px' }}>
                <h2 style={{ fontFamily: 'var(--font-display)', margin: 0, fontSize: '22px' }}>Refined Final Arguments</h2>
                <div className="grid two">
                  <div className="panel pro-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <h3 style={{ margin: 0, color: 'var(--pro-color)' }}>Final Refined Case For</h3>
                      <span className="badge pro">PRO ADVOCATE</span>
                    </div>
                    <p style={{ margin: 0, fontSize: '15px', lineHeight: '1.6', color: '#e5e7eb' }}>{result.pro.summary}</p>
                    <div style={{ borderTop: '1px solid var(--line)', paddingTop: '12px' }} className="muted">
                      <strong>Direct Rebuttal:</strong> Responding to opposing claim that <em>"{result.pro.responding_to}"</em>.
                    </div>
                    <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '8px' }}>
                      {result.pro.claims.map((claim: string) => (
                        <li key={claim} style={{ fontSize: '14px', color: '#d1d5db' }}>{claim}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="panel con-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <h3 style={{ margin: 0, color: 'var(--con-color)' }}>Final Refined Case Against</h3>
                      <span className="badge con">CON ADVOCATE</span>
                    </div>
                    <p style={{ margin: 0, fontSize: '15px', lineHeight: '1.6', color: '#e5e7eb' }}>{result.con.summary}</p>
                    <div style={{ borderTop: '1px solid var(--line)', paddingTop: '12px' }} className="muted">
                      <strong>Direct Rebuttal:</strong> Responding to opposing claim that <em>"{result.con.responding_to}"</em>.
                    </div>
                    <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '8px' }}>
                      {result.con.claims.map((claim: string) => (
                        <li key={claim} style={{ fontSize: '14px', color: '#d1d5db' }}>{claim}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            ) : null}

            {/* 4. Streamed Timeline of Debate Rounds */}
            {result.rounds && result.rounds.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', marginTop: '24px' }}>
                <div style={{ borderBottom: '1px solid var(--line)', paddingBottom: '12px' }}>
                  <h2 style={{ fontFamily: 'var(--font-display)', margin: 0, fontSize: '24px' }}>Adversarial Exchange Transcript</h2>
                  <p className="muted" style={{ margin: '4px 0 0' }}>Chronological round-by-round arguments generated dynamically by the agents.</p>
                </div>

                {result.rounds.map((round: any) => (
                  <div key={round.round_number} style={{ display: 'grid', gap: '20px', background: 'rgba(255,255,255,0.01)', border: '1px solid var(--line)', borderRadius: '12px', padding: '24px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span className="badge judge" style={{ background: 'rgba(255,255,255,0.1)', color: '#fff' }}>ROUND {round.round_number}</span>
                      <h3 style={{ margin: 0, fontFamily: 'var(--font-display)', fontSize: '20px' }}>Conflict Phase</h3>
                    </div>

                    <div className="grid two">
                      {/* Round Pro Argument (Render only if stream has delivered it) */}
                      {round.pro ? (
                        <div className="panel pro-panel" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="badge pro">FOR</span>
                            <span className="muted" style={{ fontSize: '12px' }}>Confidence: {Math.round(round.pro.confidence * 100)}%</span>
                          </div>
                          <p style={{ margin: 0, fontSize: '14px', lineHeight: '1.5', color: '#e5e7eb' }}>{round.pro.summary}</p>
                          <div style={{ fontSize: '12px' }} className="muted">
                            <strong>Responding to:</strong> {round.pro.responding_to || "No prior claim"}
                          </div>
                          {round.pro.dismantled_core_premise ? (
                            <div style={{ background: 'rgba(239, 68, 68, 0.05)', borderLeft: '2px solid var(--danger)', padding: '8px 12px', fontSize: '13px', color: '#e5e7eb' }}>
                              <strong style={{ color: 'var(--danger)', display: 'block', marginBottom: '4px' }}>Dismantling Premise:</strong>
                              {round.pro.dismantled_core_premise}
                            </div>
                          ) : null}
                          <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '6px' }} className="muted">
                            {round.pro.claims.map((claim: string) => (
                              <li key={claim} style={{ color: '#d1d5db' }}>{claim}</li>
                            ))}
                          </ul>
                          <p className="muted" style={{ fontSize: '12px', borderTop: '1px solid var(--line)', paddingTop: '10px', margin: 0 }}>
                            <strong>Reasoning:</strong> {round.pro.confidence_reasoning}
                          </p>
                        </div>
                      ) : (
                        <div className="panel" style={{ borderStyle: 'dashed', borderColor: 'var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '200px' }}>
                          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                            <div style={{ width: '20px', height: '20px', border: '2px solid rgba(255,255,255,0.1)', borderTopColor: 'var(--pro-color)', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
                            <span className="muted" style={{ fontSize: '13px' }}>Pro Agent composing...</span>
                          </div>
                        </div>
                      )}

                      {/* Round Con Argument (Render only if stream has delivered it) */}
                      {round.con ? (
                        <div className="panel con-panel" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="badge con">AGAINST</span>
                            <span className="muted" style={{ fontSize: '12px' }}>Confidence: {Math.round(round.con.confidence * 100)}%</span>
                          </div>
                          <p style={{ margin: 0, fontSize: '14px', lineHeight: '1.5', color: '#e5e7eb' }}>{round.con.summary}</p>
                          <div style={{ fontSize: '12px' }} className="muted">
                            <strong>Responding to:</strong> {round.con.responding_to || "No prior claim"}
                          </div>
                          {round.con.dismantled_core_premise ? (
                            <div style={{ background: 'rgba(239, 68, 68, 0.05)', borderLeft: '2px solid var(--danger)', padding: '8px 12px', fontSize: '13px', color: '#e5e7eb' }}>
                              <strong style={{ color: 'var(--danger)', display: 'block', marginBottom: '4px' }}>Dismantling Premise:</strong>
                              {round.con.dismantled_core_premise}
                            </div>
                          ) : null}
                          <ul style={{ paddingLeft: '20px', margin: 0, display: 'grid', gap: '6px' }} className="muted">
                            {round.con.claims.map((claim: string) => (
                              <li key={claim} style={{ color: '#d1d5db' }}>{claim}</li>
                            ))}
                          </ul>
                          <p className="muted" style={{ fontSize: '12px', borderTop: '1px solid var(--line)', paddingTop: '10px', margin: 0 }}>
                            <strong>Reasoning:</strong> {round.con.confidence_reasoning}
                          </p>
                        </div>
                      ) : round.pro ? (
                        <div className="panel" style={{ borderStyle: 'dashed', borderColor: 'var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '200px' }}>
                          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                            <div style={{ width: '20px', height: '20px', border: '2px solid rgba(255,255,255,0.1)', borderTopColor: 'var(--con-color)', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
                            <span className="muted" style={{ fontSize: '13px' }}>Con Agent composing...</span>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </>
        ) : null}
      </section>
    </main>
  );
}
