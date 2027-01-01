"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Briefcase, Books, Scales, SlidersHorizontal } from "@phosphor-icons/react";

const NAV_ITEMS = [
  { href: "/", label: "Deal Desk", icon: Scales },
  { href: "/rules", label: "Playbook Rules", icon: SlidersHorizontal },
  { href: "/ledger", label: "Ledger & Memos", icon: Books },
];

export function NavBar() {
  const pathname = usePathname();

  return (
    <header className="no-print sticky top-0 z-30 border-b border-[#1c2e4a] bg-[#0b1628] text-white">
      <div className="mx-auto flex h-16 w-full max-w-[1360px] items-center justify-between gap-2 px-3 sm:gap-3 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2 text-white no-underline sm:gap-2.5"
        >
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#334b72] bg-[#16243d] sm:h-8 sm:w-8">
            <Briefcase size={15} weight="bold" className="text-[#f59e0b]" />
          </span>
          <span className="whitespace-nowrap font-serif text-base font-semibold tracking-tight sm:text-lg">
            dealgraph
          </span>
        </Link>

        <nav
          aria-label="Primary navigation"
          className="flex min-w-0 items-center gap-1 sm:gap-2"
        >
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={`dg-control-nowrap inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors sm:px-3 sm:py-2 sm:text-sm ${
                  active
                    ? "bg-[#1c2e4a] text-white"
                    : "text-[#cbd5e1] hover:bg-[#132238] hover:text-white"
                }`}
              >
                <Icon
                  size={16}
                  weight={active ? "fill" : "regular"}
                  className="hidden shrink-0 sm:inline-block"
                />
                <span className="hidden sm:inline">{label}</span>
                <span className="sm:hidden">
                  {href === "/" ? "Desk" : href === "/rules" ? "Rules" : "Ledger"}
                </span>
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
