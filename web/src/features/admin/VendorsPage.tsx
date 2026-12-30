import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { StatusTag } from "@/components/StatusTag";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import type { Page, VendorSummary } from "@/lib/types";
import { ListTools, Pager, useListParams } from "@/components/ListTools";

export function VendorsPage() {
  const list = useListParams("status");
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["admin", "vendors", list.query],
    queryFn: ({ signal }) => api<Page<VendorSummary>>(`/admin/vendors?${list.query}`, { signal }),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <h1>Vendors</h1>
      <ListTools
        label="Search by business or email"
        search={list.search}
        filterLabel="Status"
        filter={list.filter}
        options={[
          ["PENDING", "Pending"],
          ["APPROVED", "Approved"],
          ["REJECTED", "Rejected"],
          ["SUSPENDED", "Suspended"],
        ]}
        onSearch={(search) => list.change({ search, page: "" })}
        onFilter={(status) => list.change({ status, page: "" })}
      />
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={6} />}
      {data?.items.length === 0 && (
        <EmptyState title="No vendors found">
          {list.search || list.filter ? "Try a different search or status." : "Applications will appear here."}
        </EmptyState>
      )}
      {data && data.items.length > 0 && (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Vendor list">
          <table>
            <thead>
              <tr>
                <th>Business</th>
                <th>Owner</th>
                <th>Sent</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((vendor) => (
                <tr key={vendor.id}>
                  <td>
                    <Link to={`/admin/vendors/${vendor.id}`}>{vendor.business_name}</Link>
                  </td>
                  <td>
                    {vendor.owner_name}
                    <small>{vendor.email}</small>
                  </td>
                  <td>{dateTime(vendor.submitted_at)}</td>
                  <td>
                    <StatusTag status={vendor.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && (
        <Pager
          page={data.page}
          size={data.page_size}
          total={data.total}
          onPage={(page) => list.change({ page: String(page) })}
        />
      )}
    </>
  );
}
