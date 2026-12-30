import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Field, FormError, Saved, Submit, TextArea } from "@/components/Form";
import { IssueTag } from "@/components/IssueTag";
import { Pager } from "@/components/ListTools";
import { ErrorState, Skeleton } from "@/components/States";
import { ApiError, api, messageOf } from "@/lib/api";
import { dateTime } from "@/lib/format";
import type { Issue, Page } from "@/lib/types";
import { useSession } from "@/stores/session";

/** For customers and vendors alike. An administrator answers from their own pages. */
export function HelpPage() {
  const client = useQueryClient();
  const userId = useSession((state) => state.userId);
  const [page, setPage] = useState(1);
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["issues", userId, page],
    queryFn: ({ signal }) => api<Page<Issue>>(`/me/issues?page=${page}`, { signal }),
    staleTime: 0,
  });
  const send = useMutation({
    mutationFn: ({ body }: { body: unknown; form: HTMLFormElement }) => api<Issue>("/issues", { method: "POST", body }),
    onSuccess: (_, { form }) => {
      form.reset();
      setPage(1);
      return client.invalidateQueries({ queryKey: ["issues"] });
    },
  });
  const fields = send.error instanceof ApiError ? send.error.fields : {};

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    send.mutate({ form, body: Object.fromEntries(new FormData(form)) });
  }

  return (
    <section className="page page--narrow">
      <h1>Report a problem</h1>
      <p>Tell us what went wrong. Include the booking ID, theatre or movie if it's about one. Leave out passwords.</p>
      <form onSubmit={submit}>
        <Field label="Subject" name="subject" required minLength={5} maxLength={160} error={fields.subject} />
        <TextArea
          label="What happened?"
          name="description"
          rows={5}
          required
          minLength={10}
          maxLength={2000}
          error={fields.description}
        />
        <FormError>{send.isError && messageOf(send.error)}</FormError>
        <Submit busy={send.isPending}>Send report</Submit>
        <Saved>{send.isSuccess && "Report sent. The reply will appear below."}</Saved>
      </form>

      <h2>Your reports</h2>
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={3} />}
      {data?.total === 0 && <p>You haven't reported anything.</p>}
      <ul className="history">
        {data?.items.map((issue) => (
          <li key={issue.id}>
            <div className="detail-head">
              <strong>{issue.subject}</strong>
              <IssueTag status={issue.status} />
            </div>
            <p className="written">{issue.description}</p>
            <p>{dateTime(issue.created_at)}</p>
            {issue.admin_note && (
              <div className="reason">
                <strong>Reply</strong>
                <p className="written">{issue.admin_note}</p>
              </div>
            )}
          </li>
        ))}
      </ul>
      {data && <Pager page={data.page} size={data.page_size} total={data.total} onPage={setPage} />}
    </section>
  );
}
