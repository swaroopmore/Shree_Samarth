import Link from "next/link";
export default function NotFound() {
  return (
    <section className="shell page-hero">
      <p className="eyebrow">404 · Page not found</p>
      <h1>Let’s get you back to the crease.</h1>
      <p>This page is unavailable.</p>
      <Link className="button" href="/">
        Return to the academy →
      </Link>
    </section>
  );
}
