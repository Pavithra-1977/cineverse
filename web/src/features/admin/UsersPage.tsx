import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { dateTime } from "@/lib/format";
import type { AdminUser, Page, Role } from "@/lib/types";
import { ListTools, Pager, useListParams } from "@/components/ListTools";

const ROLES: Record<Role, string> = { USER: "Customer", VENDOR: "Vendor", ADMIN: "Admin" };

export function UsersPage() {
  const list = useListParams("role");
  const client = useQueryClient();
  const [chosen, setChosen] = useState<AdminUser | null>(null);
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["admin", "users", list.query],
    queryFn: ({ signal }) => api<Page<AdminUser>>(`/admin/users?${list.query}`, { signal }),
    placeholderData: keepPreviousData,
  });
  const change = useMutation({
    mutationFn: (user: AdminUser) =>
      api(`/admin/users/${user.id}/status`, { method: "PATCH", body: { is_active: !user.is_active } }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["admin"] });
      setChosen(null);
    },
  });
  return (
    <>
      <h1>Users</h1>
      <ListTools
        label="Search by name or email"
        search={list.search}
        filterLabel="Role"
        filter={list.filter}
        options={Object.entries(ROLES)}
        onSearch={(search) => list.change({ search, page: "" })}
        onFilter={(role) => list.change({ role, page: "" })}
      />
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={6} />}
      {data?.items.length === 0 && <EmptyState title="No users found">Try a different search or role.</EmptyState>}
      {data && data.items.length > 0 && (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="User list">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Role</th>
                <th>Joined</th>
                <th>Access</th>
                <th>
                  <span className="visually-hidden">Action</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((user) => (
                <tr key={user.id}>
                  <td>
                    {user.full_name || "No name"}
                    <small>{user.email}</small>
                  </td>
                  <td>{ROLES[user.role]}</td>
                  <td>{dateTime(user.created_at)}</td>
                  <td>{user.is_active ? "Active" : "Disabled"}</td>
                  <td>
                    {user.role !== "ADMIN" && (
                      <button
                        type="button"
                        className="button button--quiet button--small"
                        aria-label={`${user.is_active ? "Disable" : "Enable"} ${user.email}`}
                        onClick={() => {
                          change.reset();
                          setChosen(user);
                        }}
                      >
                        {user.is_active ? "Disable" : "Enable"}
                      </button>
                    )}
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
      {chosen && (
        <ConfirmDialog
          title={`${chosen.is_active ? "Disable" : "Enable"} ${chosen.email}?`}
          message={
            chosen.is_active
              ? "They won't be able to use CineVerse until you enable the account again."
              : "They can use CineVerse again straight away."
          }
          action={chosen.is_active ? "Disable" : "Enable"}
          busy={change.isPending}
          error={change.isError ? messageOf(change.error) : undefined}
          onConfirm={() => change.mutate(chosen)}
          onClose={() => setChosen(null)}
        />
      )}
    </>
  );
}
