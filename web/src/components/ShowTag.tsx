import { Ban, CirclePause, Clock3, Ticket } from "lucide-react";
import type { Show } from "@/lib/types";

export function ShowTag({ show }: { show: Pick<Show, "status" | "starts_at"> }) {
  const [look, label, Icon] =
    show.status === "CANCELLED"
      ? (["rejected", "Cancelled", Ban] as const)
      : new Date(show.starts_at) <= new Date()
        ? (["past", "Started", Clock3] as const)
        : show.status === "CLOSED"
          ? (["pending", "Sales closed", CirclePause] as const)
          : (["approved", "On sale", Ticket] as const);
  return (
    <span className={`tag tag--${look}`}>
      <Icon size={16} aria-hidden /> {label}
    </span>
  );
}
