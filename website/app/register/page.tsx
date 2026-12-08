"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useStore } from "@/lib/store";

export default function RegisterPage() {
  const { register } = useStore();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <form
      className="shell stack"
      onSubmit={async (event) => {
        event.preventDefault();
        setBusy(true);
        const message = await register({ username, email, password });
        setBusy(false);
        if (message) {
          setError(message);
          return;
        }
        router.push("/");
      }}
    >
      <div className="page-head">
        <div>
          <h1>Create an account</h1>
          <p>An account lets you save favorites, review drinks, add recipes and keep an inventory.</p>
        </div>
      </div>
      <div className="panel stack" style={{ maxWidth: 520 }}>
        {error ? <p className="error">{error}</p> : null}
        <div className="field">
          <label htmlFor="username">Username</label>
          <input id="username" maxLength={45} value={username} onChange={(event) => setUsername(event.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="email">Email</label>
          <input id="email" type="email" maxLength={100} value={email} onChange={(event) => setEmail(event.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            minLength={8}
            maxLength={72}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </div>
        <p className="tiny muted">At least 8 characters. Only a hash of it is stored.</p>
        <button className="btn primary" type="submit" disabled={busy}>
          Register
        </button>
        <p className="muted tiny">
          Already registered? <Link href="/login">Log in</Link>
        </p>
      </div>
    </form>
  );
}
