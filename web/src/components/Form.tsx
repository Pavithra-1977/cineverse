import { type ComponentProps, type ReactNode, useId } from "react";

interface Shared {
  label: string;
  hint?: ReactNode;
  error?: string;
}

function Wrap({ id, label, hint, error, children }: Shared & { id: string; children: ReactNode }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && (
        <p id={`${id}-hint`} className="field__hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="field__error">
          {error}
        </p>
      )}
    </div>
  );
}

const described = (id: string, hint: unknown, error: unknown) =>
  [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;

export function Field({ label, hint, error, ...input }: Shared & ComponentProps<"input">) {
  const id = useId();
  return (
    <Wrap {...{ id, label, hint, error }}>
      <input id={id} aria-invalid={Boolean(error)} aria-describedby={described(id, hint, error)} {...input} />
    </Wrap>
  );
}

export function TextArea({ label, hint, error, ...input }: Shared & ComponentProps<"textarea">) {
  const id = useId();
  return (
    <Wrap {...{ id, label, hint, error }}>
      <textarea
        id={id}
        rows={3}
        aria-invalid={Boolean(error)}
        aria-describedby={described(id, hint, error)}
        {...input}
      />
    </Wrap>
  );
}

interface SelectProps extends Shared, ComponentProps<"select"> {
  /** The first, empty line, such as "Choose a city". */
  prompt?: string;
  options: readonly (readonly [value: string, label: string])[];
}

export function Select({ label, hint, error, prompt, options, ...input }: SelectProps) {
  const id = useId();
  return (
    <Wrap {...{ id, label, hint, error }}>
      <select id={id} aria-invalid={Boolean(error)} aria-describedby={described(id, hint, error)} {...input}>
        {prompt && <option value="">{prompt}</option>}
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </Wrap>
  );
}

/** Several tick boxes under one name. */
export function Choices(props: { label: string; name: string; options: string[]; chosen?: string[]; error?: string }) {
  const { label, name, options, chosen = [], error } = props;
  const id = useId();
  return (
    <fieldset className="field choices" aria-describedby={error && id}>
      <legend>{label}</legend>
      {options.map((option) => (
        <label key={option}>
          <input type="checkbox" name={name} value={option} defaultChecked={chosen.includes(option)} /> {option}
        </label>
      ))}
      {error && (
        <p id={id} className="field__error">
          {error}
        </p>
      )}
    </fieldset>
  );
}

/** A short confirmation that screen readers also announce. */
export const Saved = ({ children }: { children?: ReactNode }) => (
  <p role="status" className="saved">
    {children}
  </p>
);

export const FormError = ({ children }: { children?: ReactNode }) => (
  <div role="alert">{children && <p className="form-error">{children}</p>}</div>
);

export const Submit = ({ busy, children }: { busy: boolean; children: ReactNode }) => (
  <button type="submit" className="button button--wide" disabled={busy}>
    {busy ? "Please wait…" : children}
  </button>
);
