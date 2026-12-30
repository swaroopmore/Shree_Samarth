import type { Metadata } from "next";
import { AcademyPage } from "@/components/academy-page";
import { pages } from "@/lib/academy";
export const metadata: Metadata = {
  title: pages.programmes.label,
  description: pages.programmes.intro,
};
export default function Page() {
  return <AcademyPage slug="programmes" />;
}
