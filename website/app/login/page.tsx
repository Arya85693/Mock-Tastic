"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useStore } from "@/lib/store";

function LoginForm() {
  const { login } = useStore();
  const router = useRouter();
  const params = useSearchParams();
  const [username, setUsername] = useState("alex");
  const [password, setPassword] = useState("password");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <form
      className="shell stack"
      onSubmit={async (event) => {
        event.preventDefault();
        setBusy(true);
        const message = await login(username, password);
        setBusy(false);
        if (message) {
          setError(message);
          return;
        }
        const next = params.get("next") ?? "/";
        router.push(next.startsWith("/") && !next.startsWith("//") ? next : "/");
      }}
    >
      <div className="page-head">
        <div>
          <h1>Log in</h1>
          <p>Registered users can save favorites, write reviews, edit their recipes, and keep an ingredient inventory.</p>
        </div>
      </div>
      <div className="panel stack" style={{ maxWidth: 520 }}>
        <p className="banner">
          Sample accounts from the data pipeline use the password <b>password</b>, for example <b>alex</b>, <b>jordan</b> and <b>sam</b>.
        </p>
        {error ? <p className="error">{error}</p> : null}
        <div className="field">
          <label htmlFor="username">Username</label>
          <input id="username" maxLength={45} value={username} onChange={(event) => setUsername(event.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            maxLength={72}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </div>
        <button className="btn primary" type="submit" disabled={busy}>
          Log in
        </button>
        <p className="muted tiny">
          New here? <Link href="/register">Create an account</Link>
        </p>
      </div>
    </form>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<p className="shell">Loading…</p>}>
      <LoginForm />
    </Suspense>
  );
}
