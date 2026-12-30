import { Navigate, Outlet, useLocation } from "react-router";
import { AccountDisabled } from "@/components/AccountDisabled";
import { ErrorState, PageLoading } from "@/components/States";
import { ApiError } from "@/lib/api";
import { useMe } from "@/lib/queries";
import type { Me } from "@/lib/types";
import { useSession } from "@/stores/session";

/**
 * Sends people to the right page. This is only for convenience:
 * the backend checks every request again and is what keeps data safe.
 */
function Guard({ allow, loginPath = "/login" }: { allow: (me: Me) => boolean; loginPath?: string }) {
  const { ready, userId } = useSession();
  const location = useLocation();
  const me = useMe();

  if (!ready) return <PageLoading />;
  if (!userId) return <Navigate to={loginPath} replace state={{ from: location.pathname }} />;
  if (me.error instanceof ApiError && me.error.code === "ACCOUNT_DISABLED") return <AccountDisabled />;
  if (me.isError) return <ErrorState error={me.error} onRetry={() => me.refetch()} />;
  if (!me.data) return <PageLoading />;
  if (!allow(me.data)) return <Navigate to={me.data.home_path} replace />;
  return <Outlet />;
}

export const RequireLogin = () => <Guard allow={() => true} />;
export const RequireCustomer = () => <Guard allow={(me) => me.role === "USER"} />;
export const RequireAdmin = () => <Guard allow={(me) => me.role === "ADMIN"} />;
export const RequireApprovedVendor = () => (
  <Guard loginPath="/vendor/login" allow={(me) => me.role === "VENDOR" && me.vendor_status === "APPROVED"} />
);
export const RequireWaitingVendor = () => (
  <Guard loginPath="/vendor/login" allow={(me) => me.role === "VENDOR" && me.vendor_status !== "APPROVED"} />
);
export const RequireApplicant = () => (
  <Guard loginPath="/vendor/login" allow={(me) => me.role === "USER"} />
);

/** Login pages: anyone already logged in goes to their own first page. */
export function OnlyLoggedOut() {
  const { ready, userId } = useSession();
  const location = useLocation();
  const me = useMe();
  if (!ready) return <PageLoading />;
  if (!userId) return <Outlet />;
  if (me.error instanceof ApiError && me.error.code === "ACCOUNT_DISABLED") return <AccountDisabled />;
  if (me.isError) return <ErrorState error={me.error} onRetry={() => me.refetch()} />;
  if (!me.data) return <PageLoading />;
  if (me.data.role !== "USER") return <Navigate to={me.data.home_path} replace />;
  const cameFrom = (location.state as { from?: string } | null)?.from;
  const vendorSide = location.pathname.startsWith("/vendor");
  return <Navigate to={vendorSide ? "/vendor/apply" : (cameFrom ?? "/")} replace />;
}
