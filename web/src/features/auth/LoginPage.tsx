import { type FormEvent, useState } from "react";
import { Link, useLocation } from "react-router";
import { Field, FormError, Submit } from "@/components/Form";
import { supabase } from "@/lib/supabase";
import { AuthCard } from "./AuthCard";
import { authMessage } from "./authErrors";

export function LoginPage({ vendor = false }: { vendor?: boolean }) {
  const location = useLocation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.signInWithPassword({
      email: String(form.get("email")).trim(),
      password: String(form.get("password")),
    });
    setBusy(false);
    // On success the route guard moves the person to their own first page.
    if (error) setError(authMessage(error));
  }

  return (
    <AuthCard stub={vendor ? "Vendor entry" : "Admit one"} title={vendor ? "Vendor login" : "Log in"}>
      <form onSubmit={submit}>
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        <FormError>{error}</FormError>
        <Submit busy={busy}>Log in</Submit>
      </form>
      <p className="ticket__links">
        <Link to="/reset-password">Forgot your password?</Link>
        <Link to={vendor ? "/vendor/register" : "/register"} state={location.state}>
          {vendor ? "Register your theatre" : "Create an account"}
        </Link>
        <Link to={vendor ? "/login" : "/vendor/login"}>{vendor ? "Customer login" : "Vendor login"}</Link>
      </p>
    </AuthCard>
  );
}

export const VendorLoginPage = () => <LoginPage vendor />;
