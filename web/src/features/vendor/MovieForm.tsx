import { type FormEvent, type ReactNode, useState } from "react";
import { Choices, Field, FormError, Select, Submit, TextArea } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { ApiError, messageOf } from "@/lib/api";
import { useOptions } from "@/lib/queries";
import type { Credit, Movie } from "@/lib/types";

interface Props {
  movie?: Movie;
  busy: boolean;
  error: unknown;
  submit: string;
  onSave: (body: unknown) => void;
  children?: ReactNode;
}

export function MovieForm({ movie, busy, error, submit, onSave, children }: Props) {
  const options = useOptions();
  const [credits, setCredits] = useState<(Credit & { key: number })[]>(
    () => movie?.credits.map((credit, key) => ({ ...credit, key })) ?? [],
  );
  const [problems, setProblems] = useState<Record<string, string>>({});
  const fields = { ...(error instanceof ApiError ? error.fields : {}), ...problems };

  if (options.isError) return <ErrorState error={options.error} onRetry={options.refetch} />;
  if (!options.data) return <Skeleton lines={8} />;

  const edit = (key: number, change: Partial<Credit>) =>
    setCredits(credits.map((credit) => (credit.key === key ? { ...credit, ...change } : credit)));

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const lists = { genres: form.getAll("genres"), languages: form.getAll("languages"), formats: form.getAll("formats") };
    const missing = Object.entries(lists).filter(([, chosen]) => chosen.length === 0);
    setProblems(Object.fromEntries(missing.map(([name]) => [name, "Choose at least one."])));
    if (missing.length) {
      event.currentTarget.querySelector<HTMLElement>(`[name="${missing[0]![0]}"]`)?.focus();
      return;
    }
    onSave({
      title: form.get("title"),
      description: form.get("description"),
      duration_min: Number(form.get("duration_min")),
      release_date: form.get("release_date"),
      age_rating: form.get("age_rating"),
      trailer_url: form.get("trailer_url") || null,
      ...lists,
      credits: credits.map(({ key: _, ...credit }) => credit),
    });
  }

  return (
    <form onSubmit={save} className="form">
      <Field label="Title" name="title" defaultValue={movie?.title} required maxLength={200} error={fields.title} />
      <TextArea
        label="Description"
        name="description"
        defaultValue={movie?.description}
        hint="20 to 2,000 characters."
        required
        minLength={20}
        maxLength={2000}
        error={fields.description}
      />
      <div className="pair">
        <Field
          label="Running time in minutes"
          name="duration_min"
          type="number"
          min={20}
          max={400}
          defaultValue={movie?.duration_min}
          required
          error={fields.duration_min}
        />
        <Field label="Release date" name="release_date" type="date" defaultValue={movie?.release_date} required error={fields.release_date} />
      </div>
      <Select
        label="Age rating"
        name="age_rating"
        prompt="Choose a rating"
        options={options.data.age_ratings.map((rating) => [rating, rating])}
        defaultValue={movie?.age_rating}
        required
        error={fields.age_rating}
      />
      <Choices label="Genres" name="genres" options={options.data.genres} chosen={movie?.genres} error={fields.genres} />
      <Choices label="Languages" name="languages" options={options.data.languages} chosen={movie?.languages} error={fields.languages} />
      <Choices label="Formats" name="formats" options={options.data.formats} chosen={movie?.formats} error={fields.formats} />
      <Field
        label="Trailer link (optional)"
        name="trailer_url"
        type="url"
        hint="A YouTube link."
        defaultValue={movie?.trailer_url ?? ""}
        error={fields.trailer_url}
      />
      <fieldset className="credits">
        <legend>Cast and crew (optional)</legend>
        {credits.map((credit, index) => (
          <div key={credit.key} className="credits__row">
            <Select
              label="Group"
              value={credit.kind}
              options={[
                ["CAST", "Cast"],
                ["CREW", "Crew"],
              ]}
              onChange={(event) => edit(credit.key, { kind: event.target.value as Credit["kind"] })}
            />
            <Field
              label="Name"
              value={credit.person_name}
              required
              minLength={2}
              maxLength={120}
              onChange={(event) => edit(credit.key, { person_name: event.target.value })}
            />
            <Field
              label={credit.kind === "CAST" ? "Plays" : "Job"}
              value={credit.credited_as}
              required
              minLength={2}
              maxLength={120}
              onChange={(event) => edit(credit.key, { credited_as: event.target.value })}
            />
            <button
              type="button"
              className="button button--quiet button--small"
              onClick={() => setCredits(credits.filter((item) => item.key !== credit.key))}
            >
              Remove <span className="visually-hidden">person {index + 1}</span>
            </button>
          </div>
        ))}
        <button
          type="button"
          className="button button--quiet button--small"
          disabled={credits.length >= 30}
          onClick={() =>
            setCredits([
              ...credits,
              { key: Math.max(-1, ...credits.map((item) => item.key)) + 1, kind: "CAST", person_name: "", credited_as: "" },
            ])
          }
        >
          Add a person
        </button>
      </fieldset>
      <FormError>{Boolean(error) && messageOf(error)}</FormError>
      {children}
      <Submit busy={busy}>{submit}</Submit>
    </form>
  );
}
