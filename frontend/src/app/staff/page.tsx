import type { Metadata } from "next";
import { StaffPortal } from "@/components/staff-portal";
export const metadata: Metadata = {
  title: "Staff enquiry management",
  robots: { index: false, follow: false },
};
export default function Page() {
  return <StaffPortal />;
}
