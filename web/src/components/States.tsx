import type { ReactNode } from "react";
import { Link, useRouteError } from "react-router";
import { messageOf } from "@/lib/api";

export const Skeleton = ({ lines = 4 }: { lines?: number }) => (
  <div className="skeleton" aria-busy="true">
    <span className="visually-hidden">Loading</span>
    {Array.from({ length: lines }, (_, index) => (
      <span key={index} className="skeleton__line" />
    ))}
  </div>
);

/** Poster shapes, so the page doesn't jump when the movies arrive. */
export const MoviesLoading = ({ count = 6 }: { count?: number }) => (
  <div className="skeleton movie-grid" aria-busy="true">
    <span className="visually-hidden">Loading</span>
    {Array.from({ length: count }, (_, index) => (
      <div key={index}>
        <span className="skeleton__line poster" />
      </div>
    ))}
  </div>
);

export const PageLoading = () => (
  <section className="notice">
    <Skeleton lines={3} />
  </section>
);

export function ErrorState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <section className="notice" role="alert">
      <h2>That didn't load</h2>
      <p>{messageOf(error)}</p>
      <button type="button" className="button" onClick={onRetry}>
        Try again
      </button>
    </section>
  );
}

export const EmptyState = ({ title, children }: { title: string; children: ReactNode }) => (
  <div className="empty">
    <h2>{title}</h2>
    <p>{children}</p>
  </div>
);

export const NotFound = () => (
  <section className="notice">
    <h1>There's no page here</h1>
    <p>The link may be old or mistyped.</p>
    <Link to="/" className="button">
      Go to the home page
    </Link>
  </section>
);

export function RouteCrash() {
  console.error(useRouteError());
  return (
    <section className="notice" role="alert">
      <h1>This page stopped working</h1>
      <p>Reload to try again. If it keeps happening, go back to the home page.</p>
      <button type="button" className="button" onClick={() => window.location.reload()}>
        Reload
      </button>
      <a href="/" className="button button--quiet">
        Home page
      </a>
    </section>
  );
}
