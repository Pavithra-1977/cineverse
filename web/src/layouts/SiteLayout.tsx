import { NavLink, Outlet, ScrollRestoration } from "react-router";
import { AccountMenu } from "@/components/AccountMenu";
import { CityPicker } from "@/components/CityPicker";
import { Footer, Logo, OfflineBanner, SkipLink } from "@/components/Chrome";
import { Assistant } from "@/features/chatbot/ChatPanel";

export function SiteLayout() {
  return (
    <div className="site">
      <SkipLink />
      <OfflineBanner />
      <header className="topbar">
        <Logo />
        <nav className="topnav" aria-label="Browse">
          <NavLink to="/movies">Movies</NavLink>
          <NavLink to="/theatres">Theatres</NavLink>
        </nav>
        <Assistant />
        <CityPicker />
        <AccountMenu />
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
      <ScrollRestoration />
    </div>
  );
}
