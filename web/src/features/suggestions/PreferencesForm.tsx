import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Choices, FormError, Submit } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { useOptions } from "@/lib/queries";
import type { Preferences } from "@/lib/types";

/** What a customer likes. It only changes the movies suggested to them. */
export function PreferencesForm({ userId }: { userId: string }) {
  const client = useQueryClient();
  const options = useOptions();
  const saved = useQuery({
    queryKey: ["preferences", userId],
    queryFn: ({ signal }) => api<Preferences>("/me/preferences", { signal }),
  });
  const save = useMutation({
    mutationFn: (body: Preferences) => api<Preferences>("/me/preferences", { method: "PUT", body }),
    onSuccess: async (updated) => {
      client.setQueryData(["preferences", userId], updated);
      await client.invalidateQueries({ queryKey: ["suggestions"] });
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const picked = (name: string) => form.getAll(name).map(String);
    save.mutate({ genres: picked("genres"), languages: picked("languages"), formats: picked("formats") });
  }

  const broken = options.isError ? options : saved.isError ? saved : null;
  return (
    <section id="preferences" className="preferences">
      <h2>What you like</h2>
      <p>We use this to suggest movies. Leave a list empty if you don't mind.</p>
      {broken ? (
        <ErrorState error={broken.error} onRetry={broken.refetch} />
      ) : !options.data || !saved.data ? (
        <Skeleton />
      ) : (
        <form onSubmit={submit} onChange={() => save.reset()}>
          <Choices label="Genres" name="genres" options={options.data.genres} chosen={saved.data.genres} />
          <Choices label="Languages" name="languages" options={options.data.languages} chosen={saved.data.languages} />
          <Choices label="Formats" name="formats" options={options.data.formats} chosen={saved.data.formats} />
          <FormError>{save.isError && messageOf(save.error)}</FormError>
          <Submit busy={save.isPending}>Save what I like</Submit>
          <p role="status">{save.isSuccess && "Saved. Your suggestions are updated."}</p>
        </form>
      )}
    </section>
  );
}
