import { Link } from "react-router";
import { Rating } from "@/components/Rating";
import { dateTime, plural, rupees, titleCase } from "@/lib/format";
import type { ChatCardData } from "@/lib/types";

/** One database result. Nothing on it is written by the AI. */
export function ChatCard({ card, onOpen }: { card: ChatCardData; onOpen: () => void }) {
  if (card.kind === "movie")
    return (
      <>
        <Link to={`/movies/${card.id}`} onClick={onOpen}>
          {card.title}
        </Link>
        <p>
          {card.age_rating} · {card.genres.join(", ")} · {card.languages.join(", ")}
        </p>
        <Rating rating={card.rating} reviews={card.reviews} />
        <p>{card.from_paise === null ? "Not on sale here yet" : `Tickets from ${rupees(card.from_paise)}`}</p>
      </>
    );
  if (card.kind === "theatre")
    return (
      <>
        <Link to={`/theatres/${card.id}`} onClick={onOpen}>
          {card.name}
        </Link>
        <p>
          {card.address}, {card.city}
        </p>
        <Rating rating={card.rating} reviews={card.reviews} />
      </>
    );
  return (
    <>
      <Link to={`/shows/${card.id}`} onClick={onOpen}>
        {card.movie_title}, {dateTime(card.starts_at)}
      </Link>
      <p>
        {card.theatre_name}, {card.address}
      </p>
      <p>
        {card.language} · {card.format}
      </p>
      {card.categories.length > 0 ? (
        <ul>
          {card.categories.map((item) => (
            <li key={item.category}>
              {titleCase(item.category)} {rupees(item.price_paise)}, {plural(item.available, "seat")} free
            </li>
          ))}
        </ul>
      ) : (
        <p>
          From {rupees(card.from_paise)}, {plural(card.available, "seat")} left
        </p>
      )}
    </>
  );
}
