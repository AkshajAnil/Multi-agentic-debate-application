"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("local@example.com");
  const [password, setPassword] = useState("password");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const data = await login(email, password);
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("user_email", data.user.email);
      router.push("/debate");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell" style={{ display: 'flex', flexDirection: 'column', minHeight: 'calc(100vh - 80px)', justifyContent: 'center', alignItems: 'center' }}>
      <div style={{ width: '100%', maxWidth: '440px' }}>
        <div style={{ textAlign: 'center', marginBottom: '24px' }}>
          <Link href="/" className="brand" style={{ fontSize: '32px' }}>Debate.AI</Link>
          <p className="muted" style={{ marginTop: '8px' }}>Sign in to access your multi-agent workspace</p>
        </div>

        <form className="panel form" onSubmit={onSubmit} style={{ width: '100%', display: 'grid', gap: '20px' }}>
          <label className="field">
            Email address
            <input
              autoComplete="email"
              type="email"
              placeholder="name@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>

          <label className="field">
            Password
            <input
              autoComplete="current-password"
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>

          {error ? <p className="error">{error}</p> : null}

          <button className="button primary" type="submit" disabled={loading} style={{ width: '100%', marginTop: '8px' }}>
            {loading ? "Authenticating..." : "Sign in to Arena"}
          </button>

          <p className="muted" style={{ textAlign: 'center', margin: '8px 0 0', fontSize: '13px' }}>
            New to Debate.AI? <Link href="/signup" style={{ color: 'var(--accent)', fontWeight: '600' }}>Create an account</Link>
          </p>
        </form>
      </div>
    </main>
  );
}
