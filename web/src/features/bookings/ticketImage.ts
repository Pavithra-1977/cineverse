import { dateTime } from "@/lib/format";
import type { Booking } from "@/lib/types";
import { qrPath } from "./qr";

const WIDTH = 900;
const EDGE = 60;

/** Breaks text into lines no wider than the limit. */
export function wrapWords(text: string, limit: number, measure: (text: string) => number): string[] {
  const lines = [""];
  for (const word of text.split(" ")) {
    const last = lines[lines.length - 1]!;
    const longer = last ? `${last} ${word}` : word;
    if (last && measure(longer) > limit) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  return lines;
}

/** Draws the ticket as a picture, so it can be kept on a phone and shown offline. */
export async function ticketImage(booking: Booking, qrText: string): Promise<Blob> {
  const canvas = document.createElement("canvas");
  const pen = canvas.getContext("2d")!;
  const lines: { text: string; font: string; size: number; gap: number }[] = [];

  function write(text: string, size: number, gap: number, display = false) {
    const font = display ? `800 ${size}px "Big Shoulders Display", sans-serif` : `${size}px "Figtree Variable", sans-serif`;
    pen.font = font;
    for (const line of wrapWords(text, WIDTH - EDGE * 2, (part) => pen.measureText(part).width))
      lines.push({ text: line, font, size, gap: 10 });
    lines[lines.length - 1]!.gap = gap;
  }

  write(booking.movie_title, 84, 24, true);
  write(`${booking.language}, ${booking.format}, ${booking.age_rating}`, 32, 24);
  write(dateTime(booking.starts_at), 40, 24);
  write(`${booking.theatre_name}, ${booking.screen_name}`, 32, 8);
  write(booking.address, 28, 24);
  write(`Seats ${booking.seats.map((seat) => seat.label).join(", ")}`, 44, 24, true);
  write(`Booking ${booking.booking_code}`, 32, 0);

  const textHeight = lines.reduce((sum, line) => sum + line.size + line.gap, 0);
  const side = 460;
  canvas.width = WIDTH;
  canvas.height = EDGE + 24 + textHeight + 30 + side + 90;
  pen.fillStyle = "#f7efe2";
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.fillStyle = "#f5b636";
  pen.fillRect(0, 0, canvas.width, 24);
  pen.fillStyle = "#1b1206";
  pen.textBaseline = "top";
  let y = EDGE + 24;
  for (const line of lines) {
    pen.font = line.font;
    pen.fillText(line.text, EDGE, y);
    y += line.size + line.gap;
  }
  y += 30;

  const { size, path } = qrPath(qrText);
  pen.save();
  pen.fillStyle = "#ffffff";
  pen.fillRect((WIDTH - side) / 2, y, side, side);
  pen.translate((WIDTH - side) / 2, y);
  pen.scale(side / size, side / size);
  pen.fillStyle = "#000000";
  pen.fill(new Path2D(path));
  pen.restore();

  pen.font = '24px "Figtree Variable", sans-serif';
  pen.textAlign = "center";
  pen.fillText("CineVerse. Clone Hackathon Build – Educational Project. Not a real ticket.", WIDTH / 2, y + side + 28);
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("The ticket picture couldn't be made."))), "image/png"),
  );
}

export function save(blob: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
