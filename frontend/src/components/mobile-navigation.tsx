"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import { pages } from "@/lib/academy";

export function MobileNavigation() {
  const details = useRef<HTMLDetailsElement>(null);
  const pathname = usePathname();
  function close() {
    if (details.current) details.current.open = false;
  }
  return (
    <details
      className="mobile-nav"
      ref={details}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          close();
          details.current?.querySelector("summary")?.focus();
        }
      }}
    >
      <summary>Menu</summary>
      <nav aria-label="Mobile navigation">
        <Link
          href="/"
          onClick={close}
          aria-current={pathname === "/" ? "page" : undefined}
        >
          Home
        </Link>
        {Object.entries(pages).map(([slug, page]) => (
          <Link
            key={slug}
            href={`/${slug}`}
            onClick={close}
            aria-current={pathname === `/${slug}` ? "page" : undefined}
          >
            {page.label}
          </Link>
        ))}
      </nav>
    </details>
  );
}
