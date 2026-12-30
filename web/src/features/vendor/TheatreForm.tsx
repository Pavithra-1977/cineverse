import { LocateFixed } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Choices, Field, FormError, Select, Submit, TextArea } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { ApiError, messageOf } from "@/lib/api";
import { useCities, useOptions } from "@/lib/queries";
import type { Theatre } from "@/lib/types";

interface Props {
  theatre?: Theatre;
  busy: boolean;
  error: unknown;
  submit: string;
  onSave: (body: unknown) => void;
  children?: ReactNode;
}

export function TheatreForm({ theatre, busy, error, submit, onSave, children }: Props) {
  const cities = useCities();
  const options = useOptions();
  const [position, setPosition] = useState({
    latitude: theatre ? String(theatre.latitude) : "",
    longitude: theatre ? String(theatre.longitude) : "",
  });
  const [locating, setLocating] = useState("");
  const fields = error instanceof ApiError ? error.fields : {};

  const failed = [cities, options].find((query) => query.isError);
  if (failed) return <ErrorState error={failed.error} onRetry={failed.refetch} />;
  if (!cities.data || !options.data) return <Skeleton lines={6} />;

  function locate() {
    setLocating("Finding your location…");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setPosition({ latitude: coords.latitude.toFixed(6), longitude: coords.longitude.toFixed(6) });
        setLocating("Filled in from this device.");
      },
      () => setLocating("Your browser didn't share a location. Type the numbers instead."),
      { timeout: 10_000, enableHighAccuracy: true },
    );
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onSave({
      name: form.get("name"),
      city_id: form.get("city_id"),
      address: form.get("address"),
      ...position,
      facilities: form.getAll("facilities"),
    });
  }

  return (
    <form onSubmit={save} className="form">
      <Field label="Theatre name" name="name" defaultValue={theatre?.name} required minLength={2} maxLength={160} error={fields.name} />
      <Select
        label="City"
        name="city_id"
        prompt="Choose a city"
        options={cities.data.map((city) => [city.id, city.name])}
        defaultValue={theatre?.city_id}
        required
        error={fields.city_id}
      />
      <TextArea label="Address" name="address" defaultValue={theatre?.address} required minLength={10} maxLength={500} error={fields.address} />
      <div className="pair">
        {(["latitude", "longitude"] as const).map((axis) => (
          <Field
            key={axis}
            label={axis === "latitude" ? "Latitude" : "Longitude"}
            type="number"
            step="0.000001"
            min={axis === "latitude" ? -90 : -180}
            max={axis === "latitude" ? 90 : 180}
            required
            value={position[axis]}
            error={fields[axis]}
            onChange={(event) => setPosition({ ...position, [axis]: event.target.value })}
          />
        ))}
      </div>
      <p className="field__note">
        Customers see the nearest theatres first, so this needs to be right. You can copy both numbers from any map app.
      </p>
      <button type="button" className="link" onClick={locate}>
        <LocateFixed size={18} aria-hidden /> I'm at the theatre, use my location
      </button>
      <p role="status" className="field__note">
        {locating}
      </p>
      <Choices label="Facilities" name="facilities" options={options.data.facilities} chosen={theatre?.facilities} error={fields.facilities} />
      <FormError>{Boolean(error) && messageOf(error)}</FormError>
      {children}
      <Submit busy={busy}>{submit}</Submit>
    </form>
  );
}
