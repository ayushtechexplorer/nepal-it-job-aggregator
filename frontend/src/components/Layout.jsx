import {
  Bookmark as BookmarkIcon,
  Briefcase,
  ClipboardList,
  LayoutDashboard,
  Menu,
  Moon,
  Search,
  Sun,
  User,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useTheme } from "../context/ThemeContext";
import { Modal } from "./ui";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/search", label: "Search Jobs", icon: Search },
  { to: "/saved", label: "Saved Jobs", icon: BookmarkIcon },
  { to: "/applications", label: "Applications", icon: ClipboardList },
];

function LogoMark({ size = "h-9 w-9", icon = "h-5 w-5" }) {
  return (
    <span
      className={`flex ${size} shrink-0 items-center justify-center rounded-lg bg-emerald-600 text-white shadow-sm`}
    >
      <Briefcase className={icon} />
    </span>
  );
}

function NavItems({ onNavigate }) {
  return (
    <>
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `group flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              isActive
                ? "bg-accent-soft text-accent-ink"
                : "text-ink-2 hover:bg-surface-2 hover:text-ink"
            }`
          }
        >
          {({ isActive }) => (
            <>
              <Icon
                className={`h-4 w-4 ${isActive ? "text-accent" : "text-muted group-hover:text-ink-2"}`}
              />
              {label}
            </>
          )}
        </NavLink>
      ))}
    </>
  );
}

export default function Layout() {
  const { theme, toggleTheme } = useTheme();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="flex min-h-screen bg-app text-ink">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-line bg-surface md:flex">
        <div className="flex items-center gap-2.5 border-b border-line px-5 py-4">
          <LogoMark />
          <div className="min-w-0">
            <p className="truncate text-sm font-bold leading-tight text-ink">
              Nepal IT Job Finder
            </p>
            <p className="text-xs text-muted">Local job dashboard</p>
          </div>
        </div>
        <nav className="flex flex-col gap-1 p-3">
          <NavItems />
        </nav>
      </aside>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 md:hidden" role="dialog" aria-label="Navigation menu">
          <div
            className="anim-fade absolute inset-0 bg-black/50"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="anim-modal absolute left-0 top-0 flex h-full w-72 flex-col bg-surface shadow-2xl">
            <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
              <div className="flex items-center gap-2.5">
                <LogoMark size="h-8 w-8" icon="h-4 w-4" />
                <p className="text-sm font-bold text-ink">Nepal IT Job Finder</p>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close menu"
                className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex flex-col gap-1 p-3">
              <NavItems onNavigate={() => setDrawerOpen(false)} />
            </nav>
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Header: theme toggle, consistent everywhere.
            (No global search — the dropdown filters on the listing
            pages do the narrowing.) */}
        <header className="sticky top-0 z-40 border-b border-line bg-surface/90 backdrop-blur">
          <div className="flex items-center gap-2 px-3 py-2.5 sm:px-5">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-md p-2 text-muted hover:bg-surface-2 hover:text-ink md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 md:hidden">
              <LogoMark size="h-8 w-8" icon="h-4 w-4" />
            </div>
            <div className="flex-1" />
            {/* Bag icon: shortcut to saved jobs. */}
            <NavLink
              to="/saved"
              aria-label="Saved jobs"
              title="Saved jobs"
              className={({ isActive }) =>
                `flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-2 text-sm font-medium transition-colors hover:border-accent hover:text-accent-ink ${
                  isActive ? "text-accent-ink" : "text-ink-2"
                }`
              }
            >
              <Briefcase className="h-4 w-4" />
              <span className="hidden lg:inline">Saved</span>
            </NavLink>
            {/* Person icon: no accounts yet, so show the coming-soon note. */}
            <button
              type="button"
              onClick={() => setAccountOpen(true)}
              aria-label="Account"
              title="Account"
              className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
            >
              <User className="h-4 w-4" />
              <span className="hidden lg:inline">Account</span>
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={
                theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
              }
              title={theme === "dark" ? "Light mode" : "Dark mode"}
              className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
              <span className="hidden lg:inline">
                {theme === "dark" ? "Light" : "Dark"}
              </span>
            </button>
          </div>
        </header>

        <main
          key={location.pathname}
          className="anim-page mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6"
        >
          <Outlet />
        </main>

        <footer className="border-t border-line bg-surface px-4 py-3 text-center text-xs text-muted">
          Nepal IT Job Finder — personal local app. Always apply on the
          original website.
        </footer>
      </div>

      {/* Account button: user accounts do not exist yet. */}
      <Modal
        open={accountOpen}
        onClose={() => setAccountOpen(false)}
        title="Coming soon"
      >
        <p className="text-sm leading-relaxed text-ink-2">
          This feature is coming soon! User accounts and sign-in options are
          not available yet. For now, you can enjoy our service completely
          free without signing up or logging in.
        </p>
        <div className="mt-5 flex justify-end">
          <button
            type="button"
            onClick={() => setAccountOpen(false)}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
          >
            Got it
          </button>
        </div>
      </Modal>
    </div>
  );
}
