import { useMe } from "@/lib/queries";
import { ApplicationForm } from "./ApplicationForm";

export function ApplyPage() {
  const me = useMe();
  if (!me.data) return null; // The route guard has already loaded it.
  return (
    <section className="page page--narrow">
      <h1>Tell us about your theatre</h1>
      <p>
        An administrator reviews every application before you can manage screens and shows. Applying turns this login
        into a vendor account.
      </p>
      <ApplicationForm me={me.data} />
    </section>
  );
}
