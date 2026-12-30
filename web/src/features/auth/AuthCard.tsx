import type { ReactNode } from "react";

/** The form sits on a ticket, with a tear-off stub. */
export function AuthCard({ stub, title, children }: { stub: string; title: string; children: ReactNode }) {
  return (
    <section className="ticket">
      <p className="ticket__stub">{stub}</p>
      <div className="ticket__body">
        <h1>{title}</h1>
        {children}
      </div>
    </section>
  );
}
