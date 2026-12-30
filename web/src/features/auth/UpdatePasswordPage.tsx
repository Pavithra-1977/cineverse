import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { Field, FormError, Submit } from "@/components/Form";
import { PageLoading } from "@/components/States";
import { supabase } from "@/lib/supabase";
import { useSession } from "@/stores/session";
import { AuthCard } from "./AuthCard";
import { authMessage } from "./authErrors";

export function UpdatePasswordPage() {
  const { ready, userId } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password"));
    if (password !== form.get("confirm")) {
      setError("The two passwords don't match.");
      return;
    }
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.updateUser({ password });
    setBusy(false);
    if (error) setError(authMessage(error));
    else setDone(true);
  }

  if (!ready) return <PageLoading />;
  if (!userId)
    return (
      <AuthCard stub="Lost ticket" title="This link has expired">
        <p>Reset links work once and only for a short time.</p>
        <Link to="/reset-password" className="button button--wide">
          Send a new link
        </Link>
      </AuthCard>
    );
  if (done)
    return (
      <AuthCard stub="New ticket" title="Password changed">
        <p role="status">Use your new password next time you log in.</p>
        <Link to="/login" className="button button--wide">
          Continue
        </Link>
      </AuthCard>
    );
  return (
    <AuthCard stub="New ticket" title="Choose a new password">
      <form onSubmit={submit}>
        <Field
          label="New password"
          name="password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters."
          required
          minLength={8}
          maxLength={72}
        />
        <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password" required />
        <FormError>{error}</FormError>
        <Submit busy={busy}>Change password</Submit>
      </form>
    </AuthCard>
  );
}
