import { type FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field, FormError, Saved, Select } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { messageOf } from "@/lib/api";
import { plural, titleCase } from "@/lib/format";
import { useOptions, useVendorChange, useVendorData } from "@/lib/queries";
import type { MovieSummary, Page, ScreenInfo, Theatre } from "@/lib/types";
import { TheatreForm } from "./TheatreForm";

export function AddTheatrePage() {
  const navigate = useNavigate();
  const add = useVendorChange<{ id: string }>(({ id }) => navigate(`/vendor/theatres/${id}`));
  return (
    <>
      <h1>Add a theatre</h1>
      <TheatreForm
        busy={add.isPending}
        error={add.error}
        submit="Add theatre"
        onSave={(body) => add.mutate({ path: "/theatres", method: "POST", body })}
      />
    </>
  );
}

export function TheatrePage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useVendorData<Theatre>(`/theatres/${id}`);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={8} />;
  return <Details key={data.id} theatre={data} />;
}

function Details({ theatre }: { theatre: Theatre }) {
  const path = `/theatres/${theatre.id}`;
  const [closing, setClosing] = useState(false);
  const save = useVendorChange();
  const open = useVendorChange(() => setClosing(false));
  const setOpen = (is_active: boolean) => open.mutate({ path, method: "PATCH", body: { is_active } });

  return (
    <>
      <div className="detail-head">
        <h1>{theatre.name}</h1>
        {theatre.is_active ? (
          <Link to={`/vendor/shows/new?theatre=${theatre.id}`} className="button">
            Schedule a show
          </Link>
        ) : (
          <button type="button" className="button" disabled={open.isPending} onClick={() => setOpen(true)}>
            Reopen theatre
          </button>
        )}
      </div>
      {!theatre.is_active && <p>This theatre is closed, so customers can't see it.</p>}
      <Screens theatre={theatre} />
      <Movies theatre={theatre} />
      <h2>Theatre details</h2>
      <TheatreForm
        theatre={theatre}
        busy={save.isPending}
        error={save.error}
        submit="Save details"
        onSave={(body) => save.mutate({ path, method: "PATCH", body })}
      >
        <Saved>{save.isSuccess && "Details saved."}</Saved>
      </TheatreForm>
      {theatre.is_active && (
        <button type="button" className="link" onClick={() => setClosing(true)}>
          Close this theatre
        </button>
      )}
      {closing && (
        <ConfirmDialog
          title={`Close ${theatre.name}?`}
          message="Customers won't see it any more. You can reopen it at any time."
          action="Close theatre"
          busy={open.isPending}
          error={open.isError ? messageOf(open.error) : undefined}
          onConfirm={() => setOpen(false)}
          onClose={() => {
            open.reset();
            setClosing(false);
          }}
        />
      )}
    </>
  );
}

const describe = (screen: ScreenInfo) =>
  screen.seat_count
    ? `${screen.screen_type}, ${plural(screen.seat_count, "seat")}: ${screen.categories.map(titleCase).join(", ")}`
    : `${screen.screen_type}, no seats yet`;

function Screens({ theatre }: { theatre: Theatre }) {
  const [editing, setEditing] = useState("");
  return (
    <section>
      <h2>Screens</h2>
      <ul className="rows">
        {theatre.screens.map((screen) =>
          editing === screen.id ? (
            <li key={screen.id}>
              <ScreenForm screen={screen} path={`/screens/${screen.id}`} onDone={() => setEditing("")} />
            </li>
          ) : (
            <li key={screen.id}>
              <div>
                <strong className="rows__title">{screen.name}</strong>
                <p>{describe(screen)}</p>
              </div>
              <div className="rows__actions">
                <button type="button" className="button button--quiet button--small" onClick={() => setEditing(screen.id)}>
                  Rename <span className="visually-hidden">{screen.name}</span>
                </button>
                <Link to={`/vendor/screens/${screen.id}/layout`} className="button button--quiet button--small">
                  {screen.seat_count ? "Edit seats" : "Arrange seats"}
                  <span className="visually-hidden"> for {screen.name}</span>
                </Link>
              </div>
            </li>
          ),
        )}
      </ul>
      <ScreenForm key={theatre.screens.length} path={`/theatres/${theatre.id}/screens`} />
    </section>
  );
}

function ScreenForm({ screen, path, onDone }: { screen?: ScreenInfo; path: string; onDone?: () => void }) {
  const options = useOptions();
  const save = useVendorChange<unknown>(onDone);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    save.mutate({ path, method: screen ? "PATCH" : "POST", body });
  }
  return (
    <form onSubmit={submit} className="inline-form">
      <Field label={screen ? "Screen name" : "New screen name"} name="name" defaultValue={screen?.name} required maxLength={60} />
      <Select
        key={options.data ? "ready" : "loading"}
        label="Type"
        name="screen_type"
        defaultValue={screen?.screen_type}
        options={(options.data?.screen_types ?? []).map((type) => [type, type])}
      />
      <button type="submit" className="button" disabled={save.isPending || !options.data}>
        {screen ? "Save" : "Add screen"}
      </button>
      {onDone && (
        <button type="button" className="button button--quiet" onClick={onDone}>
          Cancel
        </button>
      )}
      <FormError>{save.isError && messageOf(save.error)}</FormError>
    </form>
  );
}

function Movies({ theatre }: { theatre: Theatre }) {
  const [typed, setTyped] = useState("");
  const [search, setSearch] = useState("");
  const found = useVendorData<Page<MovieSummary>>(`/movies?${new URLSearchParams({ search })}`, Boolean(search));
  const change = useVendorChange();
  const listed = new Set(theatre.movies.map((movie) => movie.id));
  const set = (movieId: string, method: "PUT" | "DELETE") =>
    change.mutate({ path: `/theatres/${theatre.id}/movies/${movieId}`, method });

  return (
    <section>
      <h2>Movies showing here</h2>
      {theatre.movies.length === 0 && <p>Search for a movie below and add it, then you can schedule shows.</p>}
      <ul className="rows">
        {theatre.movies.map((movie) => (
          <li key={movie.id}>
            <div>
              <strong className="rows__title">{movie.title}</strong>
              <p>
                {movie.duration_min} min, {movie.languages.join(", ")}
              </p>
            </div>
            <button type="button" className="button button--quiet button--small" disabled={change.isPending} onClick={() => set(movie.id, "DELETE")}>
              Remove <span className="visually-hidden">{movie.title}</span>
            </button>
          </li>
        ))}
      </ul>
      <FormError>{change.isError && messageOf(change.error)}</FormError>
      <form
        className="inline-form"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          setSearch(typed.trim());
        }}
      >
        <Field label="Find a movie to add" type="search" maxLength={100} value={typed} onChange={(event) => setTyped(event.target.value)} />
        <button type="submit" className="button">
          Search
        </button>
      </form>
      {search && found.isError && <ErrorState error={found.error} onRetry={found.refetch} />}
      {search && found.data && (
        <>
          <ul className="rows" aria-label="Search results">
            {found.data.items.map((movie) => (
              <li key={movie.id}>
                <span>{movie.title}</span>
                {listed.has(movie.id) ? (
                  <span>Added</span>
                ) : (
                  <button type="button" className="button button--quiet button--small" disabled={change.isPending} onClick={() => set(movie.id, "PUT")}>
                    Add <span className="visually-hidden">{movie.title}</span>
                  </button>
                )}
              </li>
            ))}
          </ul>
          {found.data.total === 0 && <p>No movie matches “{search}”.</p>}
          <p>
            Not in the list? <Link to="/vendor/movies/new">Add a new movie</Link>
          </p>
        </>
      )}
    </section>
  );
}
