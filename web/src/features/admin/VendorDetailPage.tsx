import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { FormError } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { StatusTag } from "@/components/StatusTag";
import { api, messageOf } from "@/lib/api";
import { dateTime, fileSize } from "@/lib/format";
import type { VendorDetail, VendorStatus } from "@/lib/types";

type Action = "approve" | "reject" | "suspend" | "reactivate";

const ACTIONS: Record<Action, { label: string; message: string; askReason: boolean }> = {
  approve: { label: "Approve", message: "They can manage theatres and shows straight away.", askReason: false },
  reject: { label: "Reject", message: "They can fix the problem and apply again.", askReason: true },
  suspend: { label: "Suspend", message: "Their vendor access stops straight away.", askReason: true },
  reactivate: { label: "Reactivate", message: "Their vendor access returns straight away.", askReason: false },
};

const AVAILABLE: Record<VendorStatus, Action[]> = {
  PENDING: ["approve", "reject"],
  APPROVED: ["suspend"],
  SUSPENDED: ["reactivate"],
  REJECTED: [],
};

const HISTORY: Record<string, string> = {
  apply: "Applied",
  resubmit: "Applied again",
  approve: "Approved",
  reject: "Rejected",
  suspend: "Suspended",
  reactivate: "Reactivated",
};

export function VendorDetailPage() {
  const { id } = useParams();
  const client = useQueryClient();
  const [action, setAction] = useState<Action | null>(null);
  const vendor = useQuery({
    queryKey: ["admin", "vendor", id],
    queryFn: ({ signal }) => api<VendorDetail>(`/admin/vendors/${id}`, { signal }),
  });
  const decide = useMutation({
    mutationFn: ({ action, reason }: { action: Action; reason: string }) =>
      api(`/admin/vendors/${id}/${action}`, {
        method: "POST",
        body: ACTIONS[action].askReason ? { reason } : undefined,
      }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["admin"] });
      setAction(null);
    },
  });
  const openFile = useMutation({
    mutationFn: async (documentId: string) => {
      // Opened before waiting, otherwise browsers treat it as a pop-up.
      const tab = window.open("about:blank", "_blank");
      try {
        const { url } = await api<{ url: string }>(`/admin/vendors/${id}/documents/${documentId}`);
        if (!tab) throw new Error("Your browser blocked the new tab. Allow pop-ups for this site and try again.");
        tab.opener = null;
        tab.location.href = url;
      } catch (error) {
        tab?.close();
        throw error;
      }
    },
  });

  if (vendor.isError) return <ErrorState error={vendor.error} onRetry={() => vendor.refetch()} />;
  if (!vendor.data) return <Skeleton lines={8} />;
  const { data } = vendor;
  return (
    <>
      <p>
        <Link to="/admin/vendors">All vendors</Link>
      </p>
      <header className="detail-head">
        <div>
          <h1>{data.business_name}</h1>
          <StatusTag status={data.status} />
        </div>
        <div className="detail-head__actions">
          {AVAILABLE[data.status].map((name, index) => (
            <button
              key={name}
              type="button"
              className={index === 0 && !ACTIONS[name].askReason ? "button" : "button button--quiet"}
              onClick={() => {
                decide.reset();
                setAction(name);
              }}
            >
              {ACTIONS[name].label}
            </button>
          ))}
        </div>
      </header>
      {data.status_reason && (
        <blockquote className="reason">
          <strong>Reason given</strong>
          <p>{data.status_reason}</p>
        </blockquote>
      )}
      <dl className="details">
        <dt>Owner</dt>
        <dd>{data.owner_name}</dd>
        <dt>Email</dt>
        <dd>{data.email}</dd>
        <dt>Phone</dt>
        <dd>{data.phone ?? "Not given"}</dd>
        <dt>Address</dt>
        <dd>{data.business_address}</dd>
        <dt>Sent</dt>
        <dd>{dateTime(data.submitted_at)}</dd>
      </dl>

      <h2>Documents</h2>
      {data.documents.length === 0 ? (
        <p className="quiet">No documents were sent.</p>
      ) : (
        <ul className="files">
          {data.documents.map((file) => (
            <li key={file.id}>
              <button type="button" className="link" onClick={() => openFile.mutate(file.id)}>
                <FileText size={18} aria-hidden /> {file.file_name}
              </button>
              <span>
                {fileSize(file.size_bytes)}, {dateTime(file.uploaded_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
      <FormError>{openFile.isError && messageOf(openFile.error)}</FormError>

      <h2>History</h2>
      {data.history.length === 0 ? (
        <p className="quiet">Nothing recorded yet.</p>
      ) : (
        <ol className="history">
          {data.history.map((item) => (
            <li key={item.at + item.action}>
              <strong>{HISTORY[item.action] ?? item.action}</strong> by {item.by}
              <small>{dateTime(item.at)}</small>
              {item.reason && <p>{item.reason}</p>}
            </li>
          ))}
        </ol>
      )}

      {action && (
        <ConfirmDialog
          title={`${ACTIONS[action].label} ${data.business_name}?`}
          message={ACTIONS[action].message}
          action={ACTIONS[action].label}
          askReason={ACTIONS[action].askReason}
          busy={decide.isPending}
          error={decide.isError ? messageOf(decide.error) : undefined}
          onConfirm={(reason) => decide.mutate({ action, reason })}
          onClose={() => setAction(null)}
        />
      )}
    </>
  );
}
