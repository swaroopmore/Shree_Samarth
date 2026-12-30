import Link from "next/link";
import { navigation, pages } from "@/lib/academy";
export function SiteHeader() {
  return (
    <header>
      <div className="shell header-inner">
        <Link
          className="brand"
          href="/"
          aria-label="Shri Samarth Cricket Academy home"
        >
          <span className="monogram" aria-hidden="true">
            S
          </span>
          <span>
            SHRI SAMARTH<small>CRICKET ACADEMY</small>
          </span>
        </Link>
        <nav className="desktop-nav" aria-label="Main navigation">
          {navigation.map((item) => (
            <Link key={item.href} href={item.href}>
              {item.label}
            </Link>
          ))}
        </nav>
        <Link className="button header-cta" href="/admissions">
          Join the academy ↗
        </Link>
        <details className="mobile-nav">
          <summary>Menu</summary>
          <nav aria-label="Mobile navigation">
            {navigation.map((item) => (
              <Link key={item.href} href={item.href}>
                {item.label}
              </Link>
            ))}
            <Link href="/admissions">Admissions</Link>
            <Link href="/contact">Contact</Link>
          </nav>
        </details>
      </div>
    </header>
  );
}
export function SiteFooter() {
  return (
    <footer>
      <div className="shell footer-grid">
        <div>
          <p className="eyebrow">Shri Samarth Cricket Academy</p>
          <h2>
            The game begins.
            <br />
            The journey continues.
          </h2>
          <p>Ahilyanagar, Maharashtra, India.</p>
        </div>
        <nav aria-label="Footer navigation">
          {Object.entries(pages).map(([slug, page]) => (
            <Link key={slug} href={`/${slug}`}>
              {page.label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="shell footer-bottom">
        <span>© Shri Samarth Cricket Academy</span>
        <span>
          Website preview · Academy information awaiting approval ·{" "}
          <Link href="/privacy">Enquiry privacy</Link>
        </span>
      </div>
    </footer>
  );
}
export function Heading({
  number,
  label,
  title,
}: {
  number: string;
  label: string;
  title: string;
}) {
  return (
    <div className="section-heading">
      <p className="eyebrow">
        <span>{number} / </span>
        {label}
      </p>
      <h2>{title}</h2>
    </div>
  );
}
export function PhotoPlaceholder({
  label,
  hero = false,
}: {
  label: string;
  hero?: boolean;
}) {
  return (
    <div
      className={`photo-placeholder ${hero ? "hero-photo" : ""}`}
      role="img"
      aria-label={`${label}: placeholder awaiting an approved academy photograph`}
    >
      <div className="pitch" aria-hidden="true">
        <i />
        <i />
        <i />
      </div>
      <div className="photo-caption">
        <strong>{label}</strong>
        <span>Academy photograph to be added</span>
      </div>
    </div>
  );
}
export function AdmissionSteps() {
  return (
    <ol className="cards steps">
      {[
        {
          title: "Enquire",
          text: "Send an enquiry using the admission form. Save your reference for follow-up.",
        },
        {
          title: "Trial session",
          text: "Discuss trial availability and arrangements with academy staff.",
        },
        {
          title: "Registration",
          text: "Complete registration after the academy confirms the next steps.",
        },
      ].map((step, index) => (
        <li className="card" key={step.title}>
          <span className="card-number">0{index + 1}</span>
          <h3>{step.title}</h3>
          <p>{step.text}</p>
        </li>
      ))}
    </ol>
  );
}
