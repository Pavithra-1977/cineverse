import { LogOut } from "lucide-react";
import { Link, useNavigate } from "react-router";
import { useMe } from "@/lib/queries";
import { supabase } from "@/lib/supabase";
import { useSession } from "@/stores/session";

export function useLogOut() {
  const navigate = useNavigate();
  return async () => {
    // "local" still logs this browser out when the network is down.
    const { error } = await supabase.auth.signOut();
    if (error) await supabase.auth.signOut({ scope: "local" });
    navigate("/", { replace: true });
  };
}

export function AccountMenu() {
  const { ready, userId } = useSession();
  const me = useMe();
  const logOut = useLogOut();
  if (!ready) return <div className="account" />;
  if (!userId)
    return (
      <nav className="account" aria-label="Account">
        <Link to="/login" className="button button--quiet">
          Log in
        </Link>
        <Link to="/register" className="button">
          Sign up
        </Link>
      </nav>
    );
  const workspace = me.data && me.data.home_path !== "/" ? me.data.home_path : null;
  return (
    <nav className="account" aria-label="Account">
      {workspace && (
        <Link to={workspace} className="button button--quiet">
          {me.data?.role === "ADMIN" ? "Admin" : "Vendor"} area
        </Link>
      )}
      {me.data?.role === "USER" && (
        <Link to="/bookings" className="button button--quiet">
          My bookings
        </Link>
      )}
      <Link to="/profile" className="button button--quiet">
        Profile
      </Link>
      <button type="button" className="button button--quiet" onClick={logOut}>
        <LogOut size={18} aria-hidden /> Log out
      </button>
    </nav>
  );
}
