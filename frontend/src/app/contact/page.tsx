import type { Metadata } from "next";
import { AcademyPage } from "@/components/academy-page";
import { pages } from "@/lib/academy";
export const metadata: Metadata = {
  title: pages.contact.label,
  description: pages.contact.intro,
};
export default function Page() {
  return <AcademyPage slug="contact" />;
}
