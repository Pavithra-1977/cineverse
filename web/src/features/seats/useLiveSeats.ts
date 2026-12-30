import { useEffect, useRef, useState } from "react";
import { liveUrl } from "@/lib/api";
import type { LiveMessage } from "@/lib/types";
import { type LiveStates, applyMessage } from "./seats";

const LONGEST_WAIT = 30_000;

/**
 * Follows a show's seats while the page is open. If the connection drops, it tries again,
 * waiting longer each time. The server always starts with the full state, so nothing is missed.
 */
export function useLiveSeats(showId: string, onReload: () => void) {
  const [states, setStates] = useState<LiveStates | null>(null);
  const [connected, setConnected] = useState(true);
  const reload = useRef(onReload);
  useEffect(() => {
    reload.current = onReload;
  });

  useEffect(() => {
    let socket: WebSocket;
    let timer: ReturnType<typeof setTimeout>;
    let failures = 0;
    let stopped = false;

    function connect() {
      socket = new WebSocket(liveUrl(`/ws/shows/${showId}`));
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data) as LiveMessage;
        if (message.type === "state") {
          failures = 0;
          setConnected(true);
        }
        if (message.type === "reload") reload.current();
        else setStates((known) => applyMessage(known, message));
      };
      socket.onclose = () => {
        if (stopped) return;
        setConnected(false);
        timer = setTimeout(connect, Math.min(LONGEST_WAIT, 1000 * 2 ** failures));
        failures += 1;
      };
    }

    // The short wait stops React's double start in development from opening two connections.
    timer = setTimeout(connect, 0);
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket?.close();
      setStates(null);
    };
  }, [showId]);

  return { states, setStates, connected };
}
