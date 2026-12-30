import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { FormError, TextArea } from "./Form";

interface Props {
  title: string;
  message: string;
  action: string;
  /** The button that changes nothing. */
  dismiss?: string;
  askReason?: boolean;
  busy: boolean;
  error?: string;
  onConfirm: (reason: string) => void;
  onClose: () => void;
}

/** A native dialog: it traps focus and closes with Escape on its own. */
export function ConfirmDialog({ title, message, action, dismiss = "Cancel", askReason, busy, error, onConfirm, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [reason, setReason] = useState("");

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    return () => element?.close();
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    onConfirm(reason.trim());
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form onSubmit={submit}>
        <h2 id={titleId}>{title}</h2>
        <p>{message}</p>
        {askReason && (
          <TextArea
            label="Reason"
            hint="The vendor will see this. Use at least 5 characters."
            required
            minLength={5}
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
        <FormError>{error}</FormError>
        <div className="dialog__actions">
          <button type="button" className="button button--quiet" onClick={onClose} disabled={busy}>
            {dismiss}
          </button>
          <button type="submit" className="button" disabled={busy || (askReason && reason.trim().length < 5)}>
            {busy ? "Please wait…" : action}
          </button>
        </div>
      </form>
    </dialog>
  );
}
