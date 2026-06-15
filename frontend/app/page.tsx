import Link from "next/link";

export default function HomePage() {
  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">Debate.AI</div>
        <nav className="nav">
          <Link className="button" href="/login">
            Login
          </Link>
          <Link className="button" href="/signup">
            Sign up
          </Link>
        </nav>
      </header>

      <section className="layout">
        <div className="hero">
          <h1>
            Adversarial <span style={{ color: 'var(--pro-color)' }}>Multi-Agent</span>
            <br />
            Debate Workspace
          </h1>
          <p className="muted" style={{ fontSize: '18px', maxWidth: '640px', margin: '0 auto 28px' }}>
            Unbiased decisions forged through structured conflict. Pro and Con agents argue 
            intensely over your query, audited by a Critic, and adjudicated by an impartial Judge.
          </p>
          <div style={{ display: 'flex', gap: '12px', justifyContent: 'center' }}>
            <Link className="button primary" href="/debate" style={{ minWidth: '160px' }}>
              Launch Debate
            </Link>
            <a className="button" href="#agents" style={{ minWidth: '160px' }}>
              Learn More
            </a>
          </div>
        </div>

        <div id="agents" className="grid" style={{ marginTop: '32px' }}>
          <div className="panel pro-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
              <h3>Pro Agent</h3>
              <span className="badge pro">FOR</span>
            </div>
            <p className="muted">
              Deeply explores the positive potential, operational gains, and opportunities of a proposal. It acts as an enthusiastic yet strictly grounded advocate, ensuring that no potential benefit is left unexpressed.
            </p>
          </div>
          
          <div className="panel con-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
              <h3>Con Agent</h3>
              <span className="badge con">AGAINST</span>
            </div>
            <p className="muted">
              Deconstructs assumptions, exposes critical failure modes, and flags operational, ethical, or financial risks. It ensures you never move forward with a blindspot.
            </p>
          </div>
          
          <div className="panel critic-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
              <h3>Critic Agent</h3>
              <span className="badge critic">AUDIT</span>
            </div>
            <p className="muted">
              Audits reasoning quality between rounds. It flags logical flaws, identifies unsupported factual claims, pushes both sides to rebut each other directly, and issues clear directions for revision.
            </p>
          </div>
        </div>

        <div className="panel judge-panel" style={{ marginTop: '16px', display: 'grid', gap: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <span className="badge judge" style={{ marginBottom: '8px' }}>SYSTEM ORCHESTRATOR</span>
              <h2>Adjudication & Final Verdict</h2>
            </div>
          </div>
          <p className="muted" style={{ margin: 0 }}>
            After multiple rigorous rounds of debate and criticism, the Judge Agent steps in. It reviews the entire transcript, weighs the evidence quality, assesses logical consistency, and issues a final mixed or absolute verdict to guide your organizational choice.
          </p>
        </div>
      </section>
    </main>
  );
}
