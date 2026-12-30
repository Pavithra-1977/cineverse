import { Star } from "lucide-react";
import { plural } from "@/lib/format";

export function Rating({ rating, reviews }: { rating: number | null; reviews: number }) {
  if (rating === null) return <span className="rating rating--none">No reviews yet</span>;
  return (
    <span className="rating">
      <Star size={16} aria-hidden /> {rating.toFixed(1)}
      <span className="rating__count">
        <span className="visually-hidden">out of 5, </span>
        {plural(reviews, "review")}
      </span>
    </span>
  );
}
