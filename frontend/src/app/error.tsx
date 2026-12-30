"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <section className="shell page-hero">
      <p className="eyebrow">Something went wrong</p>
      <h1>Let’s try that again.</h1>
      <p>
        We could not load this page. Please retry or return to the academy home
        page.
      </p>
      <div className="actions">
        <Button onClick={reset}>Try again</Button>
        <Link className="text-link" href="/">
          Return home →
        </Link>
      </div>
    </section>
  );
}
