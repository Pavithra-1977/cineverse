const INDIA = "Asia/Kolkata";

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: INDIA,
  });
}

/** Money is stored in paise, so 12000 becomes ₹120. */
export function rupees(paise: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: paise % 100 === 0 ? 0 : 2,
  }).format(paise / 100);
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** Theatre times are always Indian times, wherever the vendor's computer is. */
export const toIso = (day: string, time: string) => `${day}T${time}:00+05:30`;

/** The Indian date, as 2030-01-31, for date boxes. */
export const dayOf = (when: string | Date) => new Date(when).toLocaleDateString("en-CA", { timeZone: INDIA });

/** The Indian time, as 18:30, for time boxes. */
export const timeOf = (when: string | Date) =>
  new Date(when).toLocaleTimeString("en-GB", { timeZone: INDIA, hour: "2-digit", minute: "2-digit" });

export const clock = (when: string | Date) =>
  new Date(when).toLocaleTimeString("en-IN", { timeZone: INDIA, hour: "numeric", minute: "2-digit" });

/** What someone typed in rupees, as whole paise. */
export const toPaise = (typed: string) => Math.round(Number(typed) * 100);

/** GOLD becomes Gold. */
export const titleCase = (word: string) => word.charAt(0) + word.slice(1).toLowerCase();

export const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** A calendar day such as 2030-01-31, as Thu, 31 Jan. */
export const shortDay = (day: string) =>
  new Date(`${day}T12:00:00+05:30`).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: INDIA,
  });

export const longDate = (day: string) =>
  new Date(`${day}T12:00:00+05:30`).toLocaleDateString("en-IN", { dateStyle: "long", timeZone: INDIA });

/** 138 becomes 2 h 18 min. */
export function duration(minutes: number): string {
  const [hours, rest] = [Math.floor(minutes / 60), minutes % 60];
  return [hours && `${hours} h`, rest && `${rest} min`].filter(Boolean).join(" ");
}

/** The video id from the YouTube link the backend stores. */
export const videoId = (link: string) => new URL(link).searchParams.get("v");
