import { NavLink, Outlet, ScrollRestoration } from "react-router";
import { AccountMenu } from "@/components/AccountMenu";
import { CityPicker } from "@/components/CityPicker";
import { Footer, Logo, OfflineBanner, SkipLink, SlowBanner } from "@/components/Chrome";
import { PageChange } from "@/components/PageChange";
import { Assistant } from "@/features/chatbot/ChatPanel";

export function SiteLayout() {
  return (
    <div className="site">
      <SkipLink />
      <OfflineBanner />
      <SlowBanner />
      <header className="topbar">
        <Logo />
        <CityPicker />
        <nav className="topnav" aria-label="Browse">
          <NavLink to="/movies">Movies</NavLink>
          <NavLink to="/theatres">Theatres</NavLink>
        </nav>
        <Assistant />
        <AccountMenu />
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
      <PageChange />
      <ScrollRestoration />
    </div>
  );
}
