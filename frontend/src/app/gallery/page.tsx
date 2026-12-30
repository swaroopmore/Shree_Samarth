import type { Metadata } from "next";
import { AcademyPage } from "@/components/academy-page";
import { pages } from "@/lib/academy";
export const metadata: Metadata = {
  title: pages.gallery.label,
  description: pages.gallery.intro,
};
export default function Page() {
  return <AcademyPage slug="gallery" />;
}
