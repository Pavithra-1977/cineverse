import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { PERIODS, PeriodButtons, SalesReport } from "@/components/SalesReport";
import { ErrorState, Skeleton } from "@/components/States";
import { api } from "@/lib/api";
import { useVendorData } from "@/lib/queries";
import type { Analytics, TheatreSummary } from "@/lib/types";
import { useSession } from "@/stores/session";

export function AnalyticsPage() {
  const [params, setParams] = useSearchParams();
  const userId = useSession((state) => state.userId);
  const theatres = useVendorData<TheatreSummary[]>("/theatres");
  const wanted = params.get("days") ?? "";
  const days = PERIODS.some(([value]) => value === wanted) ? wanted : "30";
  const theatre = params.get("theatre_id") ?? "";
  const path = `/vendor/analytics?${new URLSearchParams({ days, ...(theatre && { theatre_id: theatre }) })}`;
  const { data, error, isError, refetch, isPlaceholderData } = useQuery({
    queryKey: ["vendor", userId, "analytics", path],
    queryFn: ({ signal }) => api<Analytics>(path, { signal }),
    placeholderData: keepPreviousData,
  });
  const change = (values: Record<string, string>) => {
    const next = new URLSearchParams({ days, theatre_id: theatre, ...values });
    if (!next.get("theatre_id")) next.delete("theatre_id");
    setParams(next);
  };
  return (
    <>
      <h1>Sales</h1>
      <PeriodButtons days={days} onChange={(value) => change({ days: value })} />
      <div className="tools">
        <label>
          Theatre
          <select value={theatre} onChange={(event) => change({ theatre_id: event.target.value })}>
            <option value="">All theatres</option>
            {theatres.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      </div>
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
