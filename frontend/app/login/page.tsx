"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { api } from "@/lib/api";

export default function LoginPage() {
  const { setUser } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const signingUp = mode === "signup";

  async function submit() {
    setBusy(true);
    setError("");
    try {
      const user = signingUp
        ? await api.register(username, email, password)
        : await api.login(username, password);
      setUser(user);
      router.replace("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <div className="auth-card">
        <p className="mono">Workspace</p>
        <h1>{signingUp ? "Create an account" : "Sign in"}</h1>
        <p className="sub">
          {signingUp
            ? "Your conversations are kept to your account."
            : "Pick up where you left off."}
        </p>

        {error && <p className="error">{error}</p>}

        <div className="field">
          <label className="mono" htmlFor="username">
            Username
          </label>
          <input
            id="username"
            value={username}
            autoComplete="username"
            onChange={(e) => setUsername(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
          />
        </div>

        {signingUp && (
          <div className="field">
            <label className="mono" htmlFor="email">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              autoComplete="email"
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        )}

        <div className="field">
          <label className="mono" htmlFor="password">
            Password
          </label>
          <input
            id="password"
            type="password"
            value={password}
            autoComplete={signingUp ? "new-password" : "current-password"}
            onChange={(e) => setPassword(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
          />
        </div>

        <button
          className="btn btn-primary"
          style={{ width: "100%", marginTop: "0.5rem" }}
          disabled={busy || !username || !password}
          onClick={submit}
        >
          {busy ? "Working…" : signingUp ? "Create account" : "Sign in"}
        </button>

        <p style={{ marginTop: "1.25rem", fontSize: "0.85rem" }}>
          {signingUp ? "Already have an account? " : "No account yet? "}
          <button
            className="btn-link"
            onClick={() => {
              setMode(signingUp ? "signin" : "signup");
              setError("");
            }}
          >
            {signingUp ? "Sign in" : "Create one"}
          </button>
        </p>
      </div>
    </main>
  );
}
