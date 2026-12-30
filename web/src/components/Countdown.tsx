import { useEffect, useRef, useState } from "react";

const secondsTo = (moment: number) => Math.max(0, Math.ceil((moment - Date.now()) / 1000));

/** 272 seconds becomes 4:32. */
export const countdown = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

/** Time left until a moment by this computer's clock. Calls onExpire once, at zero. */
export function Countdown({ endsAt, onExpire }: { endsAt: number; onExpire: () => void }) {
  const [left, setLeft] = useState(() => secondsTo(endsAt));
  const expire = useRef(onExpire);
  useEffect(() => {
    expire.current = onExpire;
  });

  // Compares with the clock each time, so a sleeping tab is right as soon as it wakes.
  useEffect(() => {
    const timer = setInterval(() => {
      const now = secondsTo(endsAt);
      setLeft(now);
      if (now === 0) {
        clearInterval(timer);
        expire.current();
      }
    }, 250);
    return () => clearInterval(timer);
  }, [endsAt]);

  return (
    <>
      <p className={left <= 60 ? "countdown countdown--soon" : "countdown"}>
        <span role="timer">{countdown(left)}</span> left
      </p>
      {/* Read aloud once, rather than every second. */}
      <span className="visually-hidden" role="status">
        {left <= 60 && left > 0 && "Less than one minute left on your seats."}
      </span>
    </>
  );
}
