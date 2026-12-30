import { Component, type ReactNode, Suspense, lazy, useState } from "react";
import { Skeleton } from "@/components/States";
import { SeatGrid, type SeatMapProps } from "./SeatGrid";

const Hall3D = lazy(() => import("./Hall3D"));

/** If the 3D view can't be downloaded or started, only it is replaced. Seats already chosen stay chosen. */
class Fallback extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <p className="reason" role="alert">
        The 3D view couldn't start on this device. Use the 2D map instead. It has the same seats.
      </p>
    );
  }
}

/** The 2D map, which is where everyone starts, and the 3D view for those who ask for it. */
export function SeatViews({ title, ...map }: SeatMapProps & { title: string }) {
  const [in3d, setIn3d] = useState(false);
  return (
    <>
      <div className="dates seat-views" role="group" aria-label="How to show the seats">
        <button type="button" aria-pressed={!in3d} onClick={() => setIn3d(false)}>
          2D map
        </button>
        <button type="button" aria-pressed={in3d} onClick={() => setIn3d(true)}>
          3D view
        </button>
      </div>
      {in3d ? (
        <Fallback>
          <Suspense
            fallback={
              <div className="hall3d__waiting">
                <Skeleton lines={5} />
              </div>
            }
          >
            <Hall3D {...map} title={title} />
          </Suspense>
        </Fallback>
      ) : (
        <SeatGrid {...map} />
      )}
    </>
  );
}
