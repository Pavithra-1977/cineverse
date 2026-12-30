import { Link } from "react-router";
import { Poster } from "@/components/Poster";
import { Rating } from "@/components/Rating";
import { longDate, rupees } from "@/lib/format";
import type { MovieCard } from "@/lib/types";

export const MovieGrid = ({ movies, upcoming = false }: { movies: (MovieCard & { reason?: string })[]; upcoming?: boolean }) => (
  <ul className="movie-grid">
    {movies.map((movie) => (
      <li key={movie.id}>
        <Link to={`/movies/${movie.id}`}>
          <Poster title={movie.title} url={movie.poster_url} />
          <strong>{movie.title}</strong>
        </Link>
        <span>
          {movie.age_rating} · {movie.genres.slice(0, 2).join(", ")}
        </span>
        {upcoming ? (
          <span>From {longDate(movie.release_date)}</span>
        ) : movie.reason ? (
          <span className="why">{movie.reason}</span>
        ) : (
          <Rating rating={movie.rating} reviews={movie.reviews} />
        )}
        {movie.from_paise !== null && <span className="price">Tickets from {rupees(movie.from_paise)}</span>}
      </li>
    ))}
  </ul>
);
