"use client";

import Link from "next/link";
import { useRef, useState, type FormEvent } from "react";
import { motion, useReducedMotion } from "motion/react";
import { Button } from "@/components/ui/button";
import { branches } from "@/lib/academy";

type FieldErrors = Record<string, string>;
type Receipt = { reference: string; message: string };

export function AdmissionForm() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [messageLength, setMessageLength] = useState(0);
  const pendingSubmission = useRef<{ signature: string; key: string } | null>(
    null,
  );
  const resultRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const reducedMotion = useReducedMotion();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const values = {
      contact_name: String(data.get("contact_name") || "").trim(),
      email: String(data.get("email") || "").trim(),
      phone: String(data.get("phone") || "").trim() || null,
      preferred_branch: String(data.get("preferred_branch") || ""),
      message: String(data.get("message") || "").trim(),
      adult_contact_consent: data.get("adult_contact_consent") === "on",
      website: String(data.get("website") || ""),
    };
    // Keep the same key after a network failure; do not persist personal data in browser storage.
    const signature = JSON.stringify(values);
    if (pendingSubmission.current?.signature !== signature) {
      pendingSubmission.current = { signature, key: crypto.randomUUID() };
    }
    setBusy(true);
    setError("");
    setFieldErrors({});
    try {
      const response = await fetch("/api/enquiries", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...values,
          submission_key: pendingSubmission.current.key,
        }),
        signal: AbortSignal.timeout(20000),
      });
      const body = await response.json();
      if (!response.ok) {
        if (response.status === 422 && Array.isArray(body.detail)) {
          const errors: FieldErrors = {};
          for (const issue of body.detail) {
            const field = issue.loc?.[issue.loc.length - 1];
            if (typeof field === "string")
              errors[field] = issue.msg || "Please check this field.";
          }
          setFieldErrors(errors);
          setError("Please check the highlighted fields and try again.");
          const firstField = Object.keys(errors)[0];
          formRef.current
            ?.querySelector<HTMLElement>(
              `[name="${CSS.escape(firstField || "")}"]`,
            )
            ?.focus();
        } else if (response.status === 429) {
          const retrySeconds = Number(
            response.headers.get("Retry-After") || 900,
          );
          setError(
            `Please wait about ${Math.max(1, Math.ceil(retrySeconds / 60))} minute(s) before sending another enquiry.`,
          );
        } else {
          setError(
            typeof body.detail === "string"
              ? body.detail
              : "Your enquiry could not be saved. Please try again.",
          );
        }
        return;
      }
      if (typeof body.reference !== "string")
        throw new Error("Invalid receipt");
      setReceipt(body);
      pendingSubmission.current = null;
      formRef.current?.reset();
      setMessageLength(0);
      requestAnimationFrame(() => resultRef.current?.focus());
    } catch {
      setError(
        "We could not confirm that your enquiry was saved. Your details are still in this form. Please retry; repeated attempts with the same details will not create duplicates.",
      );
    } finally {
      setBusy(false);
    }
  }

  function errorProps(name: string, description?: string) {
    return {
      "aria-invalid": Boolean(fieldErrors[name]),
      "aria-describedby":
        [description, fieldErrors[name] ? `${name}-error` : ""]
          .filter(Boolean)
          .join(" ") || undefined,
    };
  }
  function fieldError(name: string) {
    return fieldErrors[name] ? (
      <span id={`${name}-error`} className="field-error">
        {fieldErrors[name]}
      </span>
    ) : null;
  }

  return (
    <section
      id="enquiry"
      className="enquiry-section"
      aria-labelledby="enquiry-heading"
    >
      <div>
        <p className="eyebrow">Tell us you’re interested</p>
        <h2 id="enquiry-heading">Start with a conversation.</h2>
        <p>
          An adult player, parent or guardian can enquire here. Fields marked *
          are required.
        </p>
        <p className="small-note">
          Local preview: please use test details until the academy approves the
          privacy notice and contact information.
        </p>
        <p className="small-note">
          Please avoid sharing a child’s full name, date of birth, medical
          information or identity documents.
        </p>
      </div>
      {receipt ? (
        <motion.div
          className="receipt"
          initial={{ opacity: reducedMotion ? 1 : 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.2 }}
        >
          <div ref={resultRef} tabIndex={-1} role="status">
            <p className="eyebrow">Enquiry received</p>
            <h3>Thank you for getting in touch.</h3>
            <p>{receipt.message}</p>
            <p>Your reference</p>
            <strong className="reference">{receipt.reference}</strong>
            <p className="small-note">
              Save this reference. An automated email is not sent at this stage.
            </p>
          </div>
          <Button
            variant="outline"
            type="button"
            onClick={() => {
              setReceipt(null);
              setError("");
            }}
          >
            Send another enquiry
          </Button>
        </motion.div>
      ) : (
        <form onSubmit={submit} ref={formRef} aria-busy={busy}>
          <fieldset disabled={busy}>
            <legend className="sr-only">
              Admission enquiry contact details
            </legend>
            <div className="form-grid">
              <label htmlFor="contact_name">
                Adult contact’s name *
                <input
                  id="contact_name"
                  name="contact_name"
                  required
                  minLength={2}
                  maxLength={100}
                  autoComplete="name"
                  {...errorProps("contact_name")}
                />
                {fieldError("contact_name")}
              </label>
              <label htmlFor="email">
                Email address *
                <input
                  id="email"
                  name="email"
                  type="email"
                  required
                  maxLength={254}
                  autoComplete="email"
                  {...errorProps("email")}
                />
                {fieldError("email")}
              </label>
              <label htmlFor="phone">
                Phone number <span className="optional">(optional)</span>
                <input
                  id="phone"
                  name="phone"
                  type="tel"
                  maxLength={20}
                  autoComplete="tel"
                  placeholder="Include country code if applicable"
                  {...errorProps("phone")}
                />
                {fieldError("phone")}
              </label>
              <label htmlFor="preferred_branch">
                Preferred branch *
                <select
                  id="preferred_branch"
                  name="preferred_branch"
                  required
                  defaultValue=""
                  {...errorProps("preferred_branch")}
                >
                  <option value="" disabled>
                    Select a branch
                  </option>
                  {[...branches, "Not sure yet"].map((branch) => (
                    <option key={branch}>{branch}</option>
                  ))}
                </select>
                {fieldError("preferred_branch")}
              </label>
            </div>
            <label htmlFor="message">
              What would you like to know?{" "}
              <span className="optional">(optional)</span>
              <textarea
                id="message"
                name="message"
                rows={5}
                maxLength={1000}
                onChange={(event) =>
                  setMessageLength(event.target.value.length)
                }
                {...errorProps("message", "message-count")}
              />
              {fieldError("message")}
            </label>
            <p id="message-count" className="small-note character-count">
              {messageLength} / 1,000 characters
            </p>
            <div className="honeypot" aria-hidden="true">
              <label htmlFor="website">
                Leave this blank
                <input
                  id="website"
                  name="website"
                  tabIndex={-1}
                  autoComplete="off"
                />
              </label>
            </div>
            <label className="consent" htmlFor="adult_contact_consent">
              <input
                id="adult_contact_consent"
                name="adult_contact_consent"
                type="checkbox"
                required
                {...errorProps("adult_contact_consent")}
              />
              <span>
                I am 18 or older and agree that SSCA may use these details to
                respond to my admission enquiry. I have read the{" "}
                <Link href="/privacy" target="_blank" rel="noopener noreferrer">
                  enquiry privacy notice (opens in a new tab)
                </Link>
                . *
              </span>
            </label>
            {fieldError("adult_contact_consent")}
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <Button type="submit" disabled={busy}>
              {busy ? "Saving your enquiry…" : "Send enquiry ↗"}
            </Button>
            <p className="small-note">
              Sending this form does not confirm a trial, admission or player
              registration.
            </p>
          </fieldset>
        </form>
      )}
      <noscript>
        <p>
          This form needs JavaScript. Enable it to send an enquiry. No
          information has been submitted.
        </p>
      </noscript>
    </section>
  );
}
