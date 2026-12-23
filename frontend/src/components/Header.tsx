import { Button } from "@heroui/react/button";
import type { User } from "../state/account/types";
import { ROLE_LINKS } from "../config/routes";

interface Props {
  user: User | null;
  path: string;
  menuOpen: boolean;
  onToggle: () => void;
  onSignOut: () => void;
  signingOut: boolean;
}

const Header = ({
  user,
  path,
  menuOpen,
  onToggle,
  onSignOut,
  signingOut,
}: Props) => (
  <header className="border-b border-border bg-surface">
    <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
      <a
        href="/editions"
        className="text-lg font-bold text-foreground no-underline"
      >
        Bicycle Race
      </a>
      <Button
        className={`min-h-11 ${user ? "lg:hidden" : "sm:hidden"}`}
        variant="secondary"
        aria-expanded={menuOpen}
        aria-controls="main-navigation"
        onPress={onToggle}
      >
        Menu
      </Button>
      <nav
        aria-label="Main navigation"
        id="main-navigation"
        className={`w-full min-w-0 flex-col gap-2 ${user ? "lg:flex lg:w-auto lg:flex-row lg:flex-wrap lg:items-center" : "sm:flex sm:w-auto sm:flex-row sm:items-center"} ${menuOpen ? "flex" : "hidden"}`}
      >
        {[
          { href: "/editions", label: "Editions" },
          ...(user
            ? ROLE_LINKS[user.role]
            : [
                { href: "/sign-in", label: "Sign in" },
                { href: "/sign-up", label: "Create account" },
              ]),
        ].map(({ href, label }) => (
          <a
            key={href}
            href={href}
            aria-current={
              path === href || (href === "/editions" && path === "/")
                ? "page"
                : path.startsWith(href + "/")
                  ? "location"
                  : undefined
            }
            className="flex min-h-11 items-center rounded-lg px-3 text-foreground no-underline aria-[current=page]:bg-surface-secondary aria-[current=page]:underline aria-[current=location]:bg-surface-secondary aria-[current=location]:underline"
          >
            {label}
          </a>
        ))}
        {user && (
          <>
            <span className="max-w-full min-w-0 wrap-anywhere px-3 text-sm lg:max-w-48">
              {user.name} ·{" "}
              {user.role === "organiser" ? "Organiser" : "Team Lead"}
            </span>
            <Button
              variant="secondary"
              className="min-h-11"
              isDisabled={signingOut}
              onPress={onSignOut}
            >
              {signingOut ? "Signing out…" : "Sign out"}
            </Button>
          </>
        )}
      </nav>
    </div>
  </header>
);

export { Header };
