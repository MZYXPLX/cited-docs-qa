"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DemoPersonMenu } from "./demo-person-menu";
import { ThemeMenu } from "./theme-menu";

const SECTIONS = [
  { href: "/", label: "Ask" },
  { href: "/documents", label: "Documents" },
  { href: "/evaluation", label: "Evaluation" },
  { href: "/traces", label: "Traces" },
  { href: "/settings", label: "Settings" },
] as const;

export function AppHeader() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 h-(--header-height) border-b border-line bg-canvas">
      <div className="grid h-full grid-cols-[1fr_auto] grid-rows-[3.5rem_1fr] px-4 md:flex md:items-center md:gap-10 md:px-6">
        <Link href="/" className="flex items-center gap-2.5 self-center justify-self-start text-body font-semibold">
          <svg aria-hidden viewBox="0 0 20 20" className="size-5">
            <rect x="2.75" y="1.75" width="14.5" height="16.5" rx="2" fill="none" stroke="var(--ink)" strokeWidth="1.5" />
            <rect x="5.5" y="8" width="9" height="4" fill="var(--highlight)" />
            <path d="M6 5.5h8M6 10h8M6 14.5h5" stroke="var(--ink)" strokeWidth="1.25" />
          </svg>
          Cited Docs
        </Link>

        <nav aria-label="Main" className="order-last col-span-2 self-stretch md:order-0">
          <ul className="flex h-full justify-between md:justify-start md:gap-6">
            {SECTIONS.map(({ href, label }) => {
              const current = pathname === href;
              return (
                <li key={href} className="flex">
                  <Link
                    href={href}
                    aria-current={current ? "page" : undefined}
                    className={`flex items-center border-b-2 px-0.5 text-ui ${
                      current
                        ? "border-accent font-medium text-ink"
                        : "border-transparent text-ink-muted hover:text-ink"
                    }`}
                  >
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="flex items-center gap-1 self-center md:ml-auto">
          <DemoPersonMenu />
          <ThemeMenu />
        </div>
      </div>
    </header>
  );
}
