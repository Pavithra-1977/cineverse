import { Canvas } from "@react-three/fiber";
import { RotateCcw, RotateCw, ZoomIn, ZoomOut } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import type { MapSeat } from "@/lib/types";
import { type CameraHandle, HallScene } from "./HallScene";
import type { SeatMapProps } from "./SeatGrid";
import { hallOf, middleSeat } from "./hall3d";
import { describe, seatLabel } from "./seats";

/** The hall in 3D, with the same live seats as the 2D map. Loaded only when someone opens it. */
export default function Hall3D({ seats, columns, prices, chosen, locked, onToggle, title }: SeatMapProps & { title: string }) {
  const camera = useRef<CameraHandle>(null);
  const [pointed, setPointed] = useState<string | null>(null);
  const [last, setLast] = useState<string | null>(null);
  const [sittingIn, setSittingIn] = useState<string | null>(null);

  const find = (id: string | null) => seats.find((seat) => seat.id === id);
  // Kept between mouse movements, so the hall is only redrawn when a seat changes.
  const items = useMemo(
    () => seats.map((seat) => ({ seat, ...describe(seat, chosen.has(seat.id), prices) })),
    [seats, chosen, prices],
  );
  // The seat last pressed, or else one of your seats, or else a good one in the middle.
  const lastChosen = [...chosen].at(-1) ?? null;
  const next = find(last) ?? find(lastChosen) ?? middleSeat(hallOf(seats, columns), seats);
  const sitting = find(sittingIn);
  const shown = sitting ?? find(pointed) ?? find(last);
  const about = shown && items.find((item) => item.seat.id === shown.id);
  const taken = items.filter((item) => !item.free).length;

  function press(seat: MapSeat) {
    if (sitting) return;
    setLast(seat.id);
    if (!locked && describe(seat, chosen.has(seat.id), prices).free) onToggle(seat);
  }

  return (
    <div className="hall3d">
      <div className="hall3d__tools" role="group" aria-label="Camera">
        {sitting ? (
          <button type="button" className="button button--quiet" onClick={() => setSittingIn(null)}>
            Back to the whole hall
          </button>
        ) : (
          next && (
            <button type="button" className="button button--quiet" onClick={() => setSittingIn(next.id)}>
              See the screen from {seatLabel(next)}
            </button>
          )
        )}
        <span className="hall3d__icons">
          <button type="button" className="icon-button" aria-label="Turn left" onClick={() => camera.current?.turn(1)}>
            <RotateCcw size={20} aria-hidden />
          </button>
          <button type="button" className="icon-button" aria-label="Turn right" onClick={() => camera.current?.turn(-1)}>
            <RotateCw size={20} aria-hidden />
          </button>
          {!sitting && (
            <>
              <button type="button" className="icon-button" aria-label="Move closer" onClick={() => camera.current?.zoom(true)}>
                <ZoomIn size={20} aria-hidden />
              </button>
              <button type="button" className="icon-button" aria-label="Move away" onClick={() => camera.current?.zoom(false)}>
                <ZoomOut size={20} aria-hidden />
              </button>
            </>
          )}
        </span>
      </div>
      <div
        className={pointed && !sitting ? "hall3d__view hall3d__view--seat" : "hall3d__view"}
        role="img"
        aria-label={
          sitting
            ? `The screen as seen from seat ${seatLabel(sitting)}`
            : `The hall in 3D. ${items.length - taken} of ${items.length} seats are free. The 2D map lists every seat.`
        }
      >
        <Canvas flat frameloop="demand" dpr={[1, 2]} camera={{ fov: 50, near: 0.05, far: 200 }}>
          <HallScene
            seats={items}
            columns={columns}
            title={title}
            sitting={sitting ?? null}
            handle={camera}
            onPoint={(seat) => setPointed(seat?.id ?? null)}
            onPick={press}
          />
        </Canvas>
      </div>
      <p className="hall3d__about" role="status">
        {about ? (
          <>
            <strong>{seatLabel(about.seat)}</strong> {about.details}
          </>
        ) : (
          "Drag to look around. Press a seat to choose it."
        )}
      </p>
      <p className="field__note">
        Folded seats are taken or being booked, and a green marker shows yours. The real hall's size and slope may differ.
      </p>
    </div>
  );
}
