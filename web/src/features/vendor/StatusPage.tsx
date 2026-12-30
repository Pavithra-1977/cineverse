import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { ErrorState, Skeleton } from "@/components/States";
import { StatusTag } from "@/components/StatusTag";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useMe } from "@/lib/queries";
import type { Application } from "@/lib/types";
import { ApplicationForm } from "./ApplicationForm";

const TEXT = {
  PENDING: ["Verification pending", "We have your application. An administrator will check your documents."],
  REJECTED: ["Application not approved", "Fix the problem below and send your application again."],
  SUSPENDED: ["Access restricted", "Your vendor account is suspended, so theatre management is turned off."],
  APPROVED: ["You're approved", "Opening your dashboard."],
} as const;

export function StatusPage() {
  const me = useMe();
  const client = useQueryClient();
  const application = useQuery({
    queryKey: ["application", me.data?.id],
    queryFn: ({ signal }) => api<Application>("/vendor/application", { signal }),
    refetchInterval: 30_000,
  });
  const status = application.data?.status;

  // When the decision arrives, refresh the account so the guard opens the right page.
  useEffect(() => {
    if (status && status !== me.data?.vendor_status) client.invalidateQueries({ queryKey: ["me"] });
  }, [status, me.data?.vendor_status, client]);

  if (application.isError) return <ErrorState error={application.error} onRetry={() => application.refetch()} />;
  if (!application.data || !me.data)
    return (
      <section className="page page--narrow">
        <Skeleton />
      </section>
    );
  const { data } = application;
  const [title, message] = TEXT[data.status];
  return (
    <section className="page page--narrow">
      <StatusTag status={data.status} />
      <h1>{title}</h1>
      <p>{message}</p>
      {data.status_reason && (
        <blockquote className="reason">
          <strong>Reason from the administrator</strong>
          <p>{data.status_reason}</p>
        </blockquote>
      )}
      {data.status === "REJECTED" ? (
        <ApplicationForm me={me.data} previous={data} />
      ) : (
        <dl className="details">
          <dt>Business</dt>
          <dd>{data.business_name}</dd>
          <dt>Address</dt>
          <dd>{data.business_address}</dd>
          <dt>Sent</dt>
          <dd>{dateTime(data.submitted_at)}</dd>
          <dt>Documents</dt>
          <dd>{data.documents.length ? data.documents.map((file) => file.file_name).join(", ") : "None"}</dd>
        </dl>
      )}
      {data.status === "PENDING" && <p className="quiet">This page checks for a decision every 30 seconds.</p>}
    </section>
  );
}
