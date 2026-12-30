import Link from "next/link";
import { branches } from "@/lib/academy";
import { AdmissionSteps, Heading, PhotoPlaceholder } from "@/components/site";
export default function Home() {
  return (
    <>
      <section className="shell hero">
        <div>
          <p className="eyebrow">
            Ahilyanagar, Maharashtra · Two branches. One identity.
          </p>
          <h1>
            A game to love.
            <br />
            <em>A character to build.</em>
          </h1>
          <p className="hero-description">
            Shri Samarth Cricket Academy. A place for the next chapter of your
            cricket journey.
          </p>
          <div className="actions">
            <Link className="button" href="/admissions">
              Start your journey ↗
            </Link>
            <Link className="text-link" href="/locations">
              Explore our branches →
            </Link>
          </div>
          <p className="small-note">
            Jogging Track, Savedi &nbsp; / &nbsp; Wadia Park
          </p>
        </div>
        <PhotoPlaceholder label="The academy, in action" hero />
      </section>
      <div className="statement">
        <div className="shell">
          Building cricketers. Developing character. Creating champions.
        </div>
      </div>
      <section className="shell section split">
        <Heading
          number="01"
          label="Our academy"
          title="More than the score on the board."
        />
        <div>
          <p className="large-copy">
            Cricket is the beginning. The ambition goes beyond the boundary.
          </p>
          <p>
            Discover Shri Samarth Cricket Academy in Ahilyanagar, with branches
            at Jogging Track, Savedi and Wadia Park.
          </p>
          <p className="small-note">
            Our academy story and leadership details will be published after
            confirmation.
          </p>
          <Link className="text-link" href="/about">
            Get to know SSCA →
          </Link>
        </div>
      </section>
      <section className="section tinted">
        <div className="shell">
          <Heading
            number="02"
            label="Training programmes"
            title="Find your starting point."
          />
          <div className="cards">
            {[
              "Explore the game",
              "Develop your skills",
              "Prepare for the next level",
            ].map((title, index) => (
              <article className="card" key={title}>
                <span className="card-number">0{index + 1}</span>
                <h3>{title}</h3>
                <p>
                  Programme information, age eligibility and schedules are
                  awaiting academy confirmation.
                </p>
                <span className="tag">Programme preview</span>
              </article>
            ))}
          </div>
          <Link className="text-link" href="/programmes">
            Training programme updates →
          </Link>
        </div>
      </section>
      <section className="shell section split">
        <Heading
          number="03"
          label="The coaching team"
          title="The people behind the progress."
        />
        <div>
          <p className="large-copy">Meet the team behind SSCA.</p>
          <p>
            Verified coach profiles, qualifications and photographs will appear
            here once approved by the academy.
          </p>
          <Link className="text-link" href="/coaches">
            Coaching team →
          </Link>
        </div>
      </section>
      <section className="section green">
        <div className="shell">
          <Heading
            number="04"
            label="Our locations"
            title="Your cricket. Your corner of the city."
          />
          <div className="branches">
            {branches.map((branch, index) => (
              <article className="branch" key={branch}>
                <p className="eyebrow">Ahilyanagar · Branch 0{index + 1}</p>
                <h3>{branch}</h3>
                <p>
                  Exact address, training timings and directions will be added
                  after verification.
                </p>
                <Link className="text-link" href="/locations">
                  Explore location →
                </Link>
              </article>
            ))}
          </div>
        </div>
      </section>
      <section className="shell section split">
        <Heading
          number="05"
          label="Achievements & player stories"
          title="Every journey has a story."
        />
        <div>
          <p className="large-copy">A space for the moments that matter.</p>
          <p>
            Verified player achievements and approved stories are coming here.
            Records will be published after academy confirmation.
          </p>
          <Link className="text-link" href="/achievements">
            Player stories →
          </Link>
        </div>
      </section>
      <section className="shell section">
        <Heading
          number="06"
          label="Inside SSCA"
          title="Life beyond the boundary."
        />
        <div className="gallery">
          {["Training days", "The team spirit", "Match-day moments"].map(
            (label) => (
              <PhotoPlaceholder key={label} label={label} />
            ),
          )}
        </div>
        <Link className="text-link" href="/gallery">
          View the gallery →
        </Link>
      </section>
      <section className="section tinted">
        <div className="shell">
          <Heading
            number="07"
            label="Take the first step"
            title="Your next innings starts here."
          />
          <AdmissionSteps />
          <div className="actions">
            <Link className="button" href="/admissions">
              Explore admissions ↗
            </Link>
            <Link className="text-link" href="/contact">
              Contact information →
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
