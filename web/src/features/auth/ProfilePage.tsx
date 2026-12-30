import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Link } from "react-router";
import { Field, FormError, Submit } from "@/components/Form";
import { PreferencesForm } from "@/features/suggestions/PreferencesForm";
import { ApiError, api, messageOf } from "@/lib/api";
import { useMe } from "@/lib/queries";
import type { Me } from "@/lib/types";

export function ProfilePage() {
  const me = useMe();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: { full_name: string; phone: string | null }) => api<Me>("/me", { method: "PATCH", body }),
    onSuccess: (updated) => client.setQueryData(["me", updated.id], updated),
  });
  if (!me.data) return null; // The route guard has already loaded it.
  const fields = save.error instanceof ApiError ? save.error.fields : {};

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save.mutate({
      full_name: String(form.get("full_name")),
      phone: String(form.get("phone")).trim() || null,
    });
  }

  return (
    <section className="page page--narrow">
      <h1>Your profile</h1>
      <form onSubmit={submit} onChange={() => save.reset()}>
        <Field label="Email" value={me.data.email} readOnly hint="Your email can't be changed here." />
        <Field
          label="Full name"
          name="full_name"
          autoComplete="name"
          defaultValue={me.data.full_name}
          required
          minLength={2}
          maxLength={120}
          error={fields.full_name}
        />
        <Field
          label="Phone"
          name="phone"
          type="tel"
          autoComplete="tel"
          defaultValue={me.data.phone ?? ""}
          hint="10 to 15 digits."
          error={fields.phone}
        />
        <FormError>{save.isError && messageOf(save.error)}</FormError>
        <Submit busy={save.isPending}>Save profile</Submit>
        <p role="status">{save.isSuccess && "Profile saved."}</p>
      </form>
      <p>
        <Link to="/update-password">Change password</Link>
      </p>
      {me.data.role === "USER" && <PreferencesForm userId={me.data.id} />}
    </section>
  );
}
