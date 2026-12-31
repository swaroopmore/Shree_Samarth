"use client";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { staffRequest } from "@/lib/staff-client";

export function StaffLogin() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      await staffRequest("auth/login", "POST", {
        username: String(data.get("username") || "")
          .trim()
          .toLowerCase(),
        password: String(data.get("password") || ""),
      });
      form.reset();
      window.location.replace("/staff");
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Sign-in failed. Please retry.",
      );
      const password = form.elements.namedItem("password") as HTMLInputElement;
      password.value = "";
      password.focus();
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="shell page-hero staff-login">
      <p className="eyebrow">SSCA · Staff access</p>
      <h1>Welcome back.</h1>
      <p>
        Sign in with an academy-issued staff account. Public enquiries do not
        create accounts.
      </p>
      <form onSubmit={submit} aria-busy={busy}>
        <fieldset disabled={busy}>
          <legend className="sr-only">Staff sign-in</legend>
          <label htmlFor="username">
            Username
            <input
              id="username"
              name="username"
              required
              minLength={3}
              maxLength={50}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
            />
          </label>
          <label htmlFor="password">
            Passphrase
            <input
              id="password"
              name="password"
              type="password"
              required
              maxLength={128}
              autoComplete="current-password"
            />
          </label>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Sign in ↗"}
          </Button>
        </fieldset>
      </form>
      <p className="small-note">
        Need an account or a password reset? Ask the academy administrator.
        There is no public staff registration.
      </p>
      <noscript>
        JavaScript is required to sign in to this staff portal.
      </noscript>
    </section>
  );
}
