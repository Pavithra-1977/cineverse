import { WifiOff } from "lucide-react";
import { useSyncExternalStore } from "react";
import { Link } from "react-router";

export function Logo() {
  return (
    <Link to="/" className="logo">
      <img src="/logo.svg" alt="" width={36} height={36} />
      CineVerse
    </Link>
  );
}

export const SkipLink = () => (
  <a className="skip-link" href="#main">
    Skip to content
  </a>
);

export const Footer = () => (
  <footer className="footer">
    <p>
      <strong>Clone Hackathon Build – Educational Project.</strong> Movies and theatres are invented, and no real
      payments are taken.
    </p>
    <Link to="/help">Report a problem</Link>
  </footer>
);

function subscribe(update: () => void) {
  window.addEventListener("online", update);
  window.addEventListener("offline", update);
  return () => {
    window.removeEventListener("online", update);
    window.removeEventListener("offline", update);
  };
}

export function OfflineBanner() {
  const online = useSyncExternalStore(subscribe, () => navigator.onLine);
  return (
    <div role="status">
      {!online && (
        <p className="offline">
          <WifiOff size={18} aria-hidden /> You're offline. Changes can't be saved until you reconnect.
        </p>
      )}
    </div>
  );
}
