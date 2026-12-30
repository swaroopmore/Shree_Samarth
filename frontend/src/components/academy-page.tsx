import Link from "next/link";
import { branches, pages } from "@/lib/academy";
import { AdmissionSteps, PhotoPlaceholder } from "@/components/site";
import { AdmissionForm } from "@/components/admission-form";

export function AcademyPage({ slug }: { slug: string }) {
  const page = pages[slug];
  return (
    <>
      <section className="shell page-hero">
        <Link className="text-link" href="/">
          ← Back to the academy
        </Link>
        <p className="eyebrow">{page.label}</p>
        <h1>{page.title}</h1>
        <p className="large-copy">{page.intro}</p>
      </section>
      <section className="shell page-content">
        {slug === "admissions" && (
          <>
            <AdmissionSteps />
            <AdmissionForm />
            <AdmissionQuestions />
          </>
        )}
        {(slug === "locations" || slug === "contact") && (
          <div className="branches">
            {branches.map((branch, index) => (
              <article
                className="card"
                id={index === 0 ? "savedi" : "wadia-park"}
                key={branch}
              >
                <p className="eyebrow">Branch 0{index + 1}</p>
                <h2>{branch}</h2>
                <p>Ahilyanagar, Maharashtra</p>
                <p className="small-note">
                  Exact address, directions and timings awaiting confirmation.
                </p>
                <Link className="text-link" href="/admissions#enquiry">
                  Enquire about this branch →
                </Link>
              </article>
            ))}
          </div>
        )}
        {slug === "gallery" && (
          <div className="gallery">
            {["Training", "Teamwork", "Match days"].map((label) => (
              <PhotoPlaceholder key={label} label={label} />
            ))}
          </div>
        )}
        <div className="information-note">
          <p className="eyebrow">Information update</p>
          <h2>
            {slug === "admissions"
              ? "Before you plan a visit"
              : "Verified details coming soon"}
          </h2>
          <p>{page.pending}</p>
        </div>
        {slug !== "admissions" && (
          <Link className="button" href="/admissions#enquiry">
            Send an admission enquiry ↗
          </Link>
        )}
      </section>
    </>
  );
}

function AdmissionQuestions() {
  return (
    <section className="faq" aria-labelledby="questions-heading">
      <p className="eyebrow">A little clarity before you begin</p>
      <h2 id="questions-heading">Admission questions</h2>
      {[
        [
          "Does an enquiry register a player?",
          "No. Your enquiry records your interest so academy staff can follow up. It does not create a player account, reserve a place or confirm a trial.",
        ],
        [
          "Which branch can I choose?",
          "Select Jogging Track, Savedi, Wadia Park, or ‘Not sure yet’. Staff can discuss the options with you.",
        ],
        [
          "Can a parent or guardian enquire?",
          "Yes. An adult player, parent or guardian can use this form. Please share the adult contact’s details and avoid sending a child’s personal information.",
        ],
        [
          "What are the fees and training timings?",
          "Fees, eligibility, trial availability and timings will be published after academy confirmation. You can ask about these in your enquiry.",
        ],
      ].map(([question, answer]) => (
        <details key={question}>
          <summary>{question}</summary>
          <p>{answer}</p>
        </details>
      ))}
    </section>
  );
}
