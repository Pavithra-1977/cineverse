import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router";
import { FormError, Saved, Select, TextArea } from "@/components/Form";
import { ISSUE_STATES, IssueTag } from "@/components/IssueTag";
import { ErrorState, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useAdminData } from "@/lib/queries";
import type { AdminIssue } from "@/lib/types";
import { AdminList } from "./AdminList";

const ROLES = { USER: "Customer", VENDOR: "Vendor", ADMIN: "Admin" };

export const IssuesPage = () => (
  <AdminList<AdminIssue>
    title="Reported problems"
    path="/issues"
    searchLabel="Search by subject or email"
    filter={{ name: "status", label: "Status", options: Object.entries(ISSUE_STATES) }}
    empty="Problems that customers and vendors report appear here."
    columns={[
      ["Subject", (item) => <Link to={`/admin/issues/${item.id}`}>{item.subject}</Link>],
      [
        "From",
        (item) => (
          <>
            {item.reporter_name}
            <small>
              {ROLES[item.reporter_role]}, {item.reporter_email}
            </small>
          </>
        ),
      ],
      ["Sent", (item) => dateTime(item.created_at)],
      ["Status", (item) => <IssueTag status={item.status} />],
    ]}
  />
);

export function IssuePage() {
  const { id } = useParams();
  const client = useQueryClient();
  const { data, error, isError, refetch } = useAdminData<AdminIssue>(`/issues/${id}`);
  const save = useMutation({
    mutationFn: (body: unknown) => api(`/admin/issues/${id}`, { method: "PATCH", body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["admin"] }),
  });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={6} />;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save.mutate({ status: form.get("status"), admin_note: form.get("admin_note") });
  }

  return (
    <>
      <div className="detail-head">
        <h1>{data.subject}</h1>
        <IssueTag status={data.status} />
      </div>
      <p>
        {data.reporter_name}, {data.reporter_email}. {dateTime(data.created_at)}
      </p>
      <div className="reason">
        <p className="written">{data.description}</p>
      </div>
      <form key={data.id} onSubmit={submit} className="form">
        <Select label="Status" name="status" defaultValue={data.status} options={Object.entries(ISSUE_STATES)} />
        <TextArea
          label="Reply"
          name="admin_note"
          defaultValue={data.admin_note ?? ""}
          maxLength={1000}
          hint="The person who reported this can read it."
        />
        <FormError>{save.isError && messageOf(save.error)}</FormError>
        <button type="submit" className="button" disabled={save.isPending}>
          {save.isPending ? "Please wait…" : "Save"}
        </button>
        <Saved>{save.isSuccess && "Saved."}</Saved>
      </form>
      <p>
        <Link to="/admin/issues">All reports</Link>
      </p>
    </>
  );
}
