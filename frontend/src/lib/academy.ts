export const branches = ["Jogging Track, Savedi", "Wadia Park"];
export const pages: Record<
  string,
  {
    title: string;
    label: string;
    intro: string;
    pending: string;
  }
> = {
  about: {
    label: "About us",
    title: "Cricket at the heart. Character at the core.",
    intro:
      "Shri Samarth Cricket Academy is based in Ahilyanagar, Maharashtra, with branches at Jogging Track, Savedi and Wadia Park.",
    pending:
      "Academy history, establishment year and leadership details are awaiting verification.",
  },
  coaches: {
    label: "Coaches",
    title: "The people behind the progress.",
    intro: "Meet the team behind Shri Samarth Cricket Academy.",
    pending:
      "Coach names, qualifications, biographies and approved portraits have not yet been supplied.",
  },
  programmes: {
    label: "Training programmes",
    title: "Find your next chapter in cricket.",
    intro: "Explore training opportunities at SSCA.",
    pending:
      "Programme names, age eligibility, schedules and fees are awaiting academy confirmation.",
  },
  facilities: {
    label: "Facilities",
    title: "A closer look at the training environment.",
    intro:
      "Discover each branch when verified facility information is available.",
    pending:
      "Facility details and approved photographs are awaiting verification.",
  },
  locations: {
    label: "Locations",
    title: "Two branches. One academy.",
    intro:
      "Find SSCA at Jogging Track, Savedi and Wadia Park in Ahilyanagar, Maharashtra.",
    pending:
      "Exact addresses, maps, accessibility information and training timings are awaiting verification.",
  },
  achievements: {
    label: "Achievements",
    title: "The moments. The milestones. The journeys.",
    intro:
      "A future home for verified academy achievements and approved player stories.",
    pending:
      "No achievement records have been verified for publication yet. Player stories and photographs require approval.",
  },
  gallery: {
    label: "Gallery",
    title: "Inside the game. Inside SSCA.",
    intro: "A space for training, teamwork and match-day moments.",
    pending:
      "Original academy photographs have not yet been supplied. All visual panels are placeholders.",
  },
  matches: {
    label: "Matches & tournaments",
    title: "Every match, a new chapter.",
    intro:
      "Follow academy match and tournament updates once confirmed fixtures are available.",
    pending:
      "No verified fixtures, schedules or results are currently available for publication.",
  },
  admissions: {
    label: "Admissions",
    title: "Your next innings starts here.",
    intro:
      "The planned journey: enquiry, trial session and registration. An enquiry does not create a registered player account.",
    pending:
      "Trial availability, eligibility, fees, training schedules and final admission approval rules must be confirmed by the academy. Please wait for staff confirmation before planning a trial.",
  },
  contact: {
    label: "Contact us",
    title: "Let’s talk cricket.",
    intro: "Shri Samarth Cricket Academy · Ahilyanagar, Maharashtra, India.",
    pending:
      "Verified phone numbers, email addresses and office hours have not yet been supplied.",
  },
};
export const navigation = [
  { href: "/about", label: "The academy" },
  { href: "/programmes", label: "Programmes" },
  { href: "/locations", label: "Locations" },
  { href: "/matches", label: "Matches" },
];
