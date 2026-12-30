import { type FormEvent, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { Field, FormError, Saved } from "@/components/Form";
import { Poster } from "@/components/Poster";
import { ErrorState, Skeleton } from "@/components/States";
import { messageOf } from "@/lib/api";
import { useVendorChange, useVendorData } from "@/lib/queries";
import type { Movie } from "@/lib/types";
import { MovieForm } from "./MovieForm";

export function AddMoviePage() {
  const navigate = useNavigate();
  const add = useVendorChange<{ id: string }>(({ id }) => navigate(`/vendor/movies/${id}`));
  return (
    <>
      <h1>Add a movie</h1>
      <p>Search the list first, in case another vendor has already added it. You can upload a poster in the next step.</p>
      <MovieForm
        busy={add.isPending}
        error={add.error}
        submit="Add movie"
        onSave={(body) => add.mutate({ path: "/movies", method: "POST", body })}
      />
    </>
  );
}

export function MoviePage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useVendorData<Movie>(`/movies/${id}`);
  const save = useVendorChange();
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={8} />;
  return (
    <>
      <h1>{data.title}</h1>
      <div className="movie">
        <div>
          <Poster title={data.title} url={data.poster_url} />
          {data.mine && <PosterForm movie={data} />}
        </div>
        {data.mine ? (
          <MovieForm
            key={data.id}
            movie={data}
            busy={save.isPending}
            error={save.error}
            submit="Save movie"
            onSave={(body) => save.mutate({ path: `/movies/${data.id}`, method: "PUT", body })}
          >
            <Saved>{save.isSuccess && "Movie saved."}</Saved>
          </MovieForm>
        ) : (
          <Facts movie={data} />
        )}
      </div>
    </>
  );
}

function PosterForm({ movie }: { movie: Movie }) {
  const form = useRef<HTMLFormElement>(null);
  const [problem, setProblem] = useState("");
  const upload = useVendorChange(() => form.current?.reset());
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    const large = (body.get("poster") as File).size > 2 * 1024 * 1024;
    setProblem(large ? "The poster must be 2 MB or smaller." : "");
    if (!large) upload.mutate({ path: `/movies/${movie.id}/poster`, method: "POST", body });
  }
  return (
    <form ref={form} onSubmit={submit} className="poster-form">
      <Field
        label={movie.poster_url ? "Replace poster" : "Upload poster"}
        name="poster"
        type="file"
        accept=".jpg,.jpeg,.png,.webp"
        required
        hint="Tall image, JPG, PNG or WebP, up to 2 MB."
        error={problem}
      />
      <FormError>{upload.isError && messageOf(upload.error)}</FormError>
      <button type="submit" className="button" disabled={upload.isPending}>
        {upload.isPending ? "Uploading…" : "Upload"}
      </button>
      <Saved>{upload.isSuccess && "Poster saved."}</Saved>
    </form>
  );
}

function Facts({ movie }: { movie: Movie }) {
  const facts: [string, string][] = [
    ["Running time", `${movie.duration_min} minutes`],
    ["Release date", movie.release_date],
    ["Age rating", movie.age_rating],
    ["Genres", movie.genres.join(", ")],
    ["Languages", movie.languages.join(", ")],
    ["Formats", movie.formats.join(", ")],
    ...movie.credits.map((credit): [string, string] => [credit.credited_as, credit.person_name]),
  ];
  return (
    <div>
      <p>{movie.description}</p>
      <dl className="details">
        {facts.map(([name, value], index) => (
          <div key={index} className="details__pair">
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <p>You can schedule this movie. Only whoever added it can change these details.</p>
    </div>
  );
}
