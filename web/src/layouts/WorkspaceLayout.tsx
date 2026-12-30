import {
  Building2,
  CalendarClock,
  ChartColumn,
  Film,
  Flag,
  History,
  LayoutDashboard,
  type LucideIcon,
  Projector,
  Ticket,
  Users,
} from "lucide-react";
import { NavLink, Outlet, ScrollRestoration } from "react-router";
import { AccountMenu } from "@/components/AccountMenu";
import { Footer, Logo, OfflineBanner, SkipLink, SlowBanner } from "@/components/Chrome";
import { PageChange } from "@/components/PageChange";

interface Item {
  to: string;
  label: string;
  icon: LucideIcon;
}

function Workspace({ name, items }: { name: string; items: Item[] }) {
  return (
    <div className="site">
      <SkipLink />
      <OfflineBanner />
      <SlowBanner />
      <header className="topbar">
        <Logo />
        <span className="topbar__area">{name}</span>
        <AccountMenu />
      </header>
      <div className="workspace">
        <nav className="sidenav" aria-label={name}>
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to.split("/").length === 2}>
              <Icon size={18} aria-hidden /> {label}
            </NavLink>
          ))}
        </nav>
        <main id="main" tabIndex={-1} className="workspace__main">
          <Outlet />
        </main>
      </div>
      <Footer />
      <PageChange />
      <ScrollRestoration />
    </div>
  );
}

export const VendorLayout = () => (
  <Workspace
    name="Vendor"
    items={[
      { to: "/vendor", label: "Dashboard", icon: LayoutDashboard },
      { to: "/vendor/theatres", label: "Theatres", icon: Building2 },
      { to: "/vendor/movies", label: "Movies", icon: Film },
      { to: "/vendor/shows", label: "Shows", icon: CalendarClock },
      { to: "/vendor/bookings", label: "Bookings", icon: Ticket },
      { to: "/vendor/analytics", label: "Sales", icon: ChartColumn },
    ]}
  />
);

export const AdminLayout = () => (
  <Workspace
    name="Admin"
    items={[
      { to: "/admin", label: "Dashboard", icon: LayoutDashboard },
      { to: "/admin/vendors", label: "Vendors", icon: Building2 },
      { to: "/admin/users", label: "Users", icon: Users },
      { to: "/admin/theatres", label: "Theatres", icon: Projector },
      { to: "/admin/movies", label: "Movies", icon: Film },
      { to: "/admin/shows", label: "Shows", icon: CalendarClock },
      { to: "/admin/bookings", label: "Bookings", icon: Ticket },
      { to: "/admin/issues", label: "Reports", icon: Flag },
      { to: "/admin/activity", label: "Activity", icon: History },
    ]}
  />
);
