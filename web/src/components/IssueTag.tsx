import { CircleCheck, CircleDot, Clock3, type LucideIcon } from "lucide-react";
import type { IssueStatus } from "@/lib/types";

export const ISSUE_STATES: Record<IssueStatus, string> = { OPEN: "Open", IN_PROGRESS: "In progress", RESOLVED: "Resolved" };
const LOOK: Record<IssueStatus, [string, LucideIcon]> = {
  OPEN: ["pending", CircleDot],
  IN_PROGRESS: ["pending", Clock3],
  RESOLVED: ["approved", CircleCheck],
};

export function IssueTag({ status }: { status: IssueStatus }) {
  const [look, Icon] = LOOK[status];
  return (
    <span className={`tag tag--${look}`}>
      <Icon size={16} aria-hidden /> {ISSUE_STATES[status]}
    </span>
  );
}
