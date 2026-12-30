import type { Metadata } from "next";
import { AcademyPage } from "@/components/academy-page";
import { pages } from "@/lib/academy";
export const metadata: Metadata = {
  title: pages.admissions.label,
  description: pages.admissions.intro,
};
export default function Page() {
  return <AcademyPage slug="admissions" />;
}
