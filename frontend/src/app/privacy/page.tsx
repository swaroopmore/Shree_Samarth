import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Enquiry privacy notice",
  description:
    "How admission enquiry information is handled in the SSCA website preview.",
};
export default function PrivacyPage() {
  return (
    <section className="shell page-hero prose-page">
      <p className="eyebrow">Enquiry privacy · version enquiry-v1</p>
      <h1>Your enquiry. Handled with care.</h1>
      <p className="large-copy">
        This notice describes the admission enquiry feature in the current
        website preview. The academy must approve its public contact details and
        retention policy before launch.
      </p>
      <h2>What the form collects</h2>
      <p>
        Your adult contact name, email address, optional phone number, preferred
        branch, message, submission reference, consent version and submission
        time. Please do not send a child’s full name, date of birth, medical
        information or identity documents.
      </p>
      <h2>Why it is collected</h2>
      <p>
        The information is used to record your interest and support admission
        follow-up. An enquiry does not create a player account or confirm a
        trial, place or registration. Consent on this form is for enquiry
        follow-up, not marketing.
      </p>
      <h2>Where it goes</h2>
      <p>
        The website passes your submission to the academy backend and stores it
        in the configured database. Enquiry details are not available through a
        public lookup. The current local operator tool requires access to the
        server environment and database credentials. No enquiry data is sent to
        an AI provider or messaging service by this feature.
      </p>
      <h2>Spam prevention and browser storage</h2>
      <p>
        Limited submission counters use a keyed hash of the email address. Your
        form details are kept in the current page while you retry; this feature
        does not save them in localStorage or browser cookies. Closing or
        refreshing the page clears the in-memory form state.
      </p>
      <h2>Retention and requests</h2>
      <p>
        The local preview has no automatic deletion schedule. Before accepting
        real public enquiries, the academy must approve a retention period,
        publish a verified contact for access, correction and deletion requests,
        and establish an operator process for those requests. Only synthetic
        test details should be submitted to this local preview until then.
      </p>
      <Link className="button" href="/admissions#enquiry">
        Return to the enquiry form →
      </Link>
    </section>
  );
}
