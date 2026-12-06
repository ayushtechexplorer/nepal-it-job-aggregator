import { Briefcase, ClipboardList, Database, LayoutDashboard, Bookmark as BookmarkIcon, ScrollText, Search } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/search", label: "Search Jobs", icon: Search },
  { to: "/saved", label: "Saved Jobs", icon: BookmarkIcon },
  { to: "/applications", label: "Applications", icon: ClipboardList },
  { to: "/sources", label: "Sources", icon: Database },
  { to: "/logs", label: "Scraper Logs", icon: ScrollText },
];

export default function Layout() {
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-stone-200 bg-white md:flex">
        <div className="flex items-center gap-2 border-b border-stone-200 px-5 py-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-green-600 text-white">
            <Briefcase className="h-5 w-5" />
          </span>
          <div>
            <p className="text-sm font-bold leading-tight text-stone-900">
              Nepal IT Job Finder
            </p>
            <p className="text-xs text-stone-500">Local job dashboard</p>
          </div>
        </div>
        <nav className="flex flex-col gap-1 p-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium ${
                  isActive
                    ? "bg-green-50 text-green-800"
                    : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <p className="mt-auto p-4 text-xs leading-relaxed text-stone-400">
          Jobs come from permitted sources only. Listings link back to the
          original site to apply.
        </p>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-b border-stone-200 bg-white md:hidden">
          <div className="flex items-center gap-2 px-4 py-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-green-600 text-white">
              <Briefcase className="h-4 w-4" />
            </span>
            <p className="text-sm font-bold text-stone-900">
              Nepal IT Job Finder
            </p>
          </div>
          <nav className="flex gap-1 overflow-x-auto px-3 pb-2">
            {NAV.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-md px-2.5 py-1.5 text-sm font-medium ${
                    isActive
                      ? "bg-green-50 text-green-800"
                      : "text-stone-600 hover:bg-stone-100"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>

        <footer className="border-t border-stone-200 bg-white px-4 py-3 text-center text-xs text-stone-400">
          Nepal IT Job Finder — personal local app. Job data belongs to its
          original sources; always apply on the original website.
        </footer>
      </div>
    </div>
  );
}
