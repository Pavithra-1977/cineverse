import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { Field, FormError, Submit } from "@/components/Form";
import { supabase } from "@/lib/supabase";
import { AuthCard } from "./AuthCard";
import { authMessage } from "./authErrors";

export function ResetPasswordPage() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("email")).trim();
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/update-password`,
    });
    setBusy(false);
    if (error) setError(authMessage(error));
    else setSent(true);
  }

  return (
    <AuthCard stub="Lost ticket" title="Reset your password">
      {sent ? (
        <p role="status">If that email has an account, a reset link is on its way. Open it on this device.</p>
      ) : (
        <form onSubmit={submit}>
          <Field label="Email" name="email" type="email" autoComplete="email" required />
          <FormError>{error}</FormError>
          <Submit busy={busy}>Send reset link</Submit>
        </form>
      )}
      <p className="ticket__links">
        <Link to="/login">Back to login</Link>
      </p>
    </AuthCard>
  );
}
