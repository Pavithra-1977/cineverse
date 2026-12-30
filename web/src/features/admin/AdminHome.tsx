import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { Numbers } from "@/components/Numbers";
import { PeriodButtons, SalesReport } from "@/components/SalesReport";
import { ErrorState, Skeleton } from "@/components/States";
import { api } from "@/lib/api";
import { plural } from "@/lib/format";
import { useAdminData } from "@/lib/queries";
import type { AdminDashboard, Analytics } from "@/lib/types";

export function AdminHome() {
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["admin", "dashboard"],
    queryFn: ({ signal }) => api<AdminDashboard>("/admin/dashboard", { signal }),
  });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={6} />;
  const waiting = data.pending_vendors;
  return (
    <>
      <h1>Platform overview</h1>
      <div className={waiting ? "callout callout--active" : "callout"}>
        <p>
          {waiting === 0
            ? "No vendor applications are waiting."
            : `${waiting} vendor ${waiting === 1 ? "application is" : "applications are"} waiting for a decision.`}
        </p>
        <Link to="/admin/vendors?status=PENDING" className="button">
          Review applications
        </Link>
      </div>
      <div className={data.open_issues ? "callout callout--active" : "callout"}>
        <p>
          {data.open_issues === 0
            ? "No reported problems are waiting."
            : `${plural(data.open_issues, "reported problem")} still to resolve.`}
        </p>
        <Link to="/admin/issues" className="button">
          See reports
        </Link>
      </div>
      <Numbers
        items={[
          ["Customers", data.customers],
          ["Approved vendors", data.vendors],
          ["Theatres", data.theatres],
          ["Movies", data.movies],
          ["Upcoming shows", data.upcoming_shows],
          ["Confirmed bookings", data.confirmed_bookings],
        ]}
      />
      <PlatformSales />
    </>
  );
}

function PlatformSales() {
  const [days, setDays] = useState("30");
  const { data, error, isError, refetch, isPlaceholderData } = useAdminData<Analytics>(`/analytics?days=${days}`, true);
  return (
    <>
      <h2>Bookings across the platform</h2>
      <PeriodButtons days={days} onChange={setDays} />
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : data ? (
        <SalesReport data={data} busy={isPlaceholderData} />
      ) : (
        <Skeleton lines={8} />
      )}
    </>
  );
}
