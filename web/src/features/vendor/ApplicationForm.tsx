import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, type FormEvent, useState } from "react";
import { Field, FormError, Submit, TextArea } from "@/components/Form";
import { ApiError, api, messageOf } from "@/lib/api";
import { fileSize } from "@/lib/format";
import type { Application, Me } from "@/lib/types";

const MAX_FILES = 5;
const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["application/pdf", "image/jpeg", "image/png"];

export function fileProblem(files: Pick<File, "name" | "size" | "type">[]): string {
  if (files.length > MAX_FILES) return `Choose up to ${MAX_FILES} files.`;
  const wrong = files.find((file) => !TYPES.includes(file.type));
  if (wrong) return `${wrong.name} is not a PDF, JPG or PNG file.`;
  const large = files.find((file) => file.size > MAX_BYTES);
  return large ? `${large.name} is larger than 5 MB.` : "";
}

export function ApplicationForm({ me, previous }: { me: Me; previous?: Application }) {
  const client = useQueryClient();
  const [files, setFiles] = useState<File[]>([]);
  const problem = fileProblem(files);
  const send = useMutation({
    mutationFn: (body: FormData) => api("/vendor/application", { method: previous ? "PUT" : "POST", body }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["application"] });
      // The role changes to vendor, so the route guard moves on to the status page.
      await client.invalidateQueries({ queryKey: ["me"] });
    },
  });
  const fields = send.error instanceof ApiError ? send.error.fields : {};

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!problem) send.mutate(new FormData(event.currentTarget));
  }

  return (
    <form onSubmit={submit}>
      <Field
        label="Your full name"
        name="full_name"
        autoComplete="name"
        defaultValue={me.full_name}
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
        defaultValue={me.phone ?? ""}
        hint="10 to 15 digits."
        required
        error={fields.phone}
      />
      <Field
        label="Business or theatre name"
        name="business_name"
        autoComplete="organization"
        defaultValue={previous?.business_name}
        required
        minLength={2}
        maxLength={160}
        error={fields.business_name}
      />
      <TextArea
        label="Business address"
        name="business_address"
        autoComplete="street-address"
        defaultValue={previous?.business_address}
        required
        minLength={10}
        maxLength={500}
        error={fields.business_address}
      />
      <Field
        label="Verification documents"
        name="documents"
        type="file"
        multiple
        accept=".pdf,.jpg,.jpeg,.png"
        required
        hint="For example a licence or registration. 1 to 5 files, PDF, JPG or PNG, up to 5 MB each. This is a student project, so use sample files, not real documents."
        error={problem || fields.documents}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setFiles([...(event.target.files ?? [])])}
      />
      {files.length > 0 && (
        <ul className="files">
          {files.map((file) => (
            <li key={file.name}>
              {file.name} <span>{fileSize(file.size)}</span>
            </li>
          ))}
        </ul>
      )}
      <FormError>{send.isError && messageOf(send.error)}</FormError>
      <Submit busy={send.isPending}>{previous ? "Send again" : "Send application"}</Submit>
    </form>
  );
}
