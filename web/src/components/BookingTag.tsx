import { Ban, CircleCheck } from "lucide-react";

export const BookingTag = ({ status }: { status: "CONFIRMED" | "CANCELLED" }) =>
  status === "CONFIRMED" ? (
    <span className="tag tag--approved">
      <CircleCheck size={16} aria-hidden /> Confirmed
    </span>
  ) : (
    <span className="tag tag--rejected">
      <Ban size={16} aria-hidden /> Cancelled
    </span>
  );
