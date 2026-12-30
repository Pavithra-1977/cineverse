import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { Saved } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { MovieForm } from "@/features/vendor/MovieForm";
import { api } from "@/lib/api";
import { useAdminData } from "@/lib/queries";
import type { Movie } from "@/lib/types";

export function CorrectMoviePage() {
  const { id } = useParams();
  const client = useQueryClient();
  const { data, error, isError, refetch } = useAdminData<Movie>(`/movies/${id}`);
  const save = useMutation({
    mutationFn: (body: unknown) => api(`/admin/movies/${id}`, { method: "PATCH", body }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["admin"] });
      await client.invalidateQueries({ queryKey: ["browse"] });
    },
  });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={8} />;
  return (
    <>
      <h1>{data.title}</h1>
      <p>
        Every vendor shares these details, so change them only to fix a mistake.{" "}
        <Link to={`/movies/${data.id}`}>See the public page</Link>
      </p>
      <MovieForm
        key={data.id}
        movie={data}
        busy={save.isPending}
        error={save.error}
        submit="Save corrections"
        onSave={(body) => save.mutate(body)}
      >
        <Saved>{save.isSuccess && "Corrections saved."}</Saved>
      </MovieForm>
    </>
  );
}
