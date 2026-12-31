import type { Metadata } from "next";
import { StaffLogin } from "@/components/staff-login";
export const metadata: Metadata = {
  title: "Staff sign-in",
  robots: { index: false, follow: false },
};
export default function Page() {
  return <StaffLogin />;
}
