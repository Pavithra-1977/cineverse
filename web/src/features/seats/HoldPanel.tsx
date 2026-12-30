import { Countdown } from "@/components/Countdown";
import { plural, rupees } from "@/lib/format";
import type { TimedHold } from "./SeatsPage";

interface Props {
  hold: TimedHold;
  busy: boolean;
  onContinue: () => void;
  onRelease: () => void;
  onExpire: () => void;
}

export const HoldPanel = ({ hold, busy, onContinue, onRelease, onExpire }: Props) => (
  <div className="seat-bar__row">
    <div>
      <strong>
        {plural(hold.seats.length, "seat")} held for you: {hold.seats.map((seat) => seat.label).join(", ")}
      </strong>
      <span className="price">{rupees(hold.total_paise)}</span>
    </div>
    <Countdown endsAt={hold.endsAt} onExpire={onExpire} />
    <div className="layout-tools">
      <button type="button" className="button button--quiet" disabled={busy} onClick={onRelease}>
        Change seats
      </button>
      <button type="button" className="button" disabled={busy} onClick={onContinue}>
        {busy ? "Please wait…" : "Continue to payment"}
      </button>
    </div>
  </div>
);
