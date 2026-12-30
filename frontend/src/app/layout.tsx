import type { Metadata } from "next";
import { SiteFooter, SiteHeader } from "@/components/site";
import "./globals.css";
export const metadata: Metadata = {
  title: {
    default: "Shri Samarth Cricket Academy | Ahilyanagar",
    template: "%s | Shri Samarth Cricket Academy",
  },
  description:
    "Explore Shri Samarth Cricket Academy in Ahilyanagar, Maharashtra, our Jogging Track, Savedi and Wadia Park branches, and the admission journey.",
  robots: { index: false, follow: false },
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <SiteHeader />
        <main id="main-content">{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}
