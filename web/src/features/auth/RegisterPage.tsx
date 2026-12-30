import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { Field, FormError, Submit } from "@/components/Form";
import { supabase } from "@/lib/supabase";
import { AuthCard } from "./AuthCard";
import { authMessage } from "./authErrors";

export function RegisterPage({ vendor = false }: { vendor?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sentTo, setSentTo] = useState("");
  const loginPath = vendor ? "/vendor/login" : "/login";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email")).trim();
    const password = String(form.get("password"));
    if (password !== form.get("confirm")) {
      setError("The two passwords don't match.");
      return;
    }
    setBusy(true);
    setError("");
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        data: { full_name: String(form.get("full_name")).trim() },
        emailRedirectTo: `${window.location.origin}${vendor ? "/vendor/apply" : "/"}`,
      },
    });
    setBusy(false);
    if (error) setError(authMessage(error));
    // No session means Supabase wants the email confirmed first.
    else if (!data.session) setSentTo(email);
  }

  if (sentTo)
    return (
      <AuthCard stub="Almost there" title="Check your email">
        <p>
          We sent a link to <strong>{sentTo}</strong>. Open it to confirm your account
          {vendor ? ", then log in to add your business details." : ", then log in."}
        </p>
        <Link to={loginPath} className="button button--wide">
          Go to login
        </Link>
      </AuthCard>
    );

  return (
    <AuthCard stub={vendor ? "Vendor entry" : "Admit one"} title={vendor ? "Register your theatre" : "Create your account"}>
      {vendor && <p>First create a login. Next you'll add your business details and documents.</p>}
      <form onSubmit={submit}>
        <Field label="Full name" name="full_name" autoComplete="name" required minLength={2} maxLength={120} />
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters."
          required
          minLength={8}
          maxLength={72}
        />
        <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" required />
        <FormError>{error}</FormError>
        <Submit busy={busy}>{vendor ? "Continue" : "Create account"}</Submit>
      </form>
      <p className="ticket__links">
        <Link to={loginPath}>Already registered? Log in</Link>
        {!vendor && <Link to="/vendor/register">Own a theatre? Register it</Link>}
      </p>
    </AuthCard>
  );
}

export const VendorRegisterPage = () => <RegisterPage vendor />;
