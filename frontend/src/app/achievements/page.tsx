import type { Metadata } from "next";
import { AcademyPage } from "@/components/academy-page";
import { pages } from "@/lib/academy";
export const metadata: Metadata = {
  title: pages.achievements.label,
  description: pages.achievements.intro,
};
export default function Page() {
  return <AcademyPage slug="achievements" />;
}
