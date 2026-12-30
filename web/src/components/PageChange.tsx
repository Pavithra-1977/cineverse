import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigation } from "react-router";

/**
 * Does on every page change what a browser does for ordinary pages: sets the tab's title,
 * moves the keyboard to the new page and tells screen readers its name.
 */
export function PageChange() {
  const { pathname, hash } = useLocation();
  const loading = useNavigation().state !== "idle";
  const [name, setName] = useState("");
  const first = useRef(true);

  useEffect(() => {
    // The heading appears once the page's data has loaded, so keep watching for it.
    const read = () => {
      const heading = pathname === "/" ? "" : (document.querySelector("main h1")?.textContent?.trim() ?? "");
      document.title = heading ? `${heading} · CineVerse` : "CineVerse, movie tickets";
      if (!first.current) setName(heading || "Home page");
    };
    read();
    const main = document.getElementById("main");
    if (!main) return;
    const watcher = new MutationObserver(read);
    watcher.observe(main, { childList: true, subtree: true, characterData: true });
    return () => watcher.disconnect();
  }, [pathname]);

  useEffect(() => {
    if (first.current) first.current = false;
    else if (!hash) document.getElementById("main")?.focus({ preventScroll: true });
  }, [pathname, hash]);

  return (
    <>
      {loading && <div className="page-loading" />}
      <p className="visually-hidden" aria-live="polite" data-page-name>
        {name && `Page: ${name}`}
      </p>
    </>
  );
}
