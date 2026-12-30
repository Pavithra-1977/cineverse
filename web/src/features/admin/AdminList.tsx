import type { ReactNode } from "react";
import { ListTools, Pager, useListParams } from "@/components/ListTools";
import { type Column, RecordTable } from "@/components/RecordTable";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { useAdminData } from "@/lib/queries";
import type { Page } from "@/lib/types";

interface Props<T> {
  title: string;
  /** The endpoint after /admin. */
  path: string;
  columns: Column<T>[];
  empty: string;
  searchLabel?: string;
  filter?: { name: string; label: string; options: [value: string, label: string][]; all?: string };
  children?: ReactNode;
}

/** A searchable list with pages, used by every monitoring screen. */
export function AdminList<T extends { id: string }>(props: Props<T>) {
  const { title, path, columns, empty, searchLabel, filter, children } = props;
  const list = useListParams(filter?.name ?? "filter");
  const { data, error, isError, refetch } = useAdminData<Page<T>>(`${path}?${list.query}`, true);
  return (
    <>
      <h1>{title}</h1>
      {children}
      {searchLabel && (
        <ListTools
          label={searchLabel}
          search={list.search}
          filterLabel={filter?.label}
          filter={list.filter}
          options={filter?.options}
          all={filter?.all}
          onSearch={(search) => list.change({ search, page: "" })}
          onFilter={(value) => list.change({ [filter!.name]: value, page: "" })}
        />
      )}
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={6} />}
      {data?.items.length === 0 && <EmptyState title="Nothing found">{empty}</EmptyState>}
      {data && data.items.length > 0 && <RecordTable label={title} columns={columns} items={data.items} />}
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
