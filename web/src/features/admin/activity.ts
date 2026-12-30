const WORDS: Record<string, string> = {
  "vendor.apply": "applied as a vendor",
  "vendor.resubmit": "sent a vendor application again",
  "vendor.approve": "approved vendor",
  "vendor.reject": "rejected vendor",
  "vendor.suspend": "suspended vendor",
  "vendor.reactivate": "reactivated vendor",
  "user.disable": "disabled user",
  "user.enable": "enabled user",
  "show.cancel": "cancelled a show of",
  "movie.correct": "corrected the movie",
  "issue.open": "reopened the report",
  "issue.in_progress": "started on the report",
  "issue.resolved": "resolved the report",
};

/** What happened, in words. An action nobody has written words for yet is still shown. */
export const actionWords = (action: string) => WORDS[action] ?? action.replace(/[._]/g, " ");
