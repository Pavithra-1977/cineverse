import { Ban, CircleCheck, CircleX, Clock3, type LucideIcon } from "lucide-react";
import type { VendorStatus } from "@/lib/types";

const LOOK: Record<VendorStatus, [string, LucideIcon]> = {
  PENDING: ["Pending", Clock3],
  APPROVED: ["Approved", CircleCheck],
  REJECTED: ["Rejected", CircleX],
  SUSPENDED: ["Suspended", Ban],
};

export function StatusTag({ status }: { status: VendorStatus }) {
  const [label, Icon] = LOOK[status];
  return (
    <span className={`tag tag--${status.toLowerCase()}`}>
      <Icon size={16} aria-hidden /> {label}
    </span>
  );
}
