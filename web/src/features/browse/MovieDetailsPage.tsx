import { Link, useParams } from "react-router";
import { useChosenCity } from "@/components/CityPicker";
import { Poster } from "@/components/Poster";
import { Rating } from "@/components/Rating";
import { ErrorState, PageLoading } from "@/components/States";
import { duration, longDate, rupees } from "@/lib/format";
import { useBrowse } from "@/lib/queries";
import type { Credit, MovieDetails } from "@/lib/types";
import { Reviews } from "./Reviews";
import { Trailer } from "./Trailer";

const People = ({ title, people }: { title: string; people: Credit[] }) =>
  people.length > 0 && (
    <section>
      <h2>{title}</h2>
      <ul className="people">
        {people.map((person, index) => (
          <li key={index}>
            <strong>{person.person_name}</strong>
            <span>{person.credited_as}</span>
          </li>
        ))}
      </ul>
    </section>
  );

export function MovieDetailsPage() {
  const { id } = useParams();
  const { city } = useChosenCity();
  const { data, error, isError, refetch } = useBrowse<MovieDetails>(`/movies/${id}`, { city_id: city?.id });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <PageLoading />;
  const where = city ? `in ${city.name}` : "yet";
  return (
    <article className="page">
      <div className="movie-head">
        <Poster title={data.title} url={data.poster_url} />
        <div>
          <h1>{data.title}</h1>
          <Rating rating={data.rating} reviews={data.reviews} />
          <p className="movie-head__facts">
            {data.age_rating} · {duration(data.duration_min)} · {longDate(data.release_date)}
          </p>
          <p>{data.description}</p>
          <dl className="details">
            <dt>Genres</dt>
            <dd>{data.genres.join(", ")}</dd>
            <dt>Languages</dt>
            <dd>{data.languages.join(", ")}</dd>
            <dt>Formats</dt>
            <dd>{data.formats.join(", ")}</dd>
          </dl>
          <div className="layout-tools">
            {data.from_paise !== null && (
              <Link to={`/movies/${data.id}/shows`} className="button">
                See showtimes, from {rupees(data.from_paise)}
              </Link>
            )}
            {data.trailer_url && <Trailer title={data.title} link={data.trailer_url} />}
          </div>
          {data.from_paise === null && <p>No tickets on sale {where}.</p>}
        </div>
      </div>
      <People title="Cast" people={data.credits.filter((person) => person.kind === "CAST")} />
      <People title="Crew" people={data.credits.filter((person) => person.kind === "CREW")} />
      <Reviews path={`/movies/${data.id}`} />
    </article>
  );
}
