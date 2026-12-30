import { Play, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { videoId } from "@/lib/format";

/** Loads the YouTube player only when asked, so nothing is sent to YouTube before that. */
export function Trailer({ title, link }: { title: string; link: string }) {
  const [open, setOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (open) dialog.current?.showModal();
  }, [open]);
  return (
    <>
      <button type="button" className="button button--quiet button--small" onClick={() => setOpen(true)}>
        <Play size={18} aria-hidden /> Watch trailer
      </button>
      {open && (
        <dialog ref={dialog} className="trailer" aria-label={`${title} trailer`} onClose={() => setOpen(false)}>
          <button type="button" className="button button--quiet" onClick={() => dialog.current?.close()}>
            <X size={18} aria-hidden /> Close
          </button>
          <iframe
            title={`${title} trailer`}
            src={`https://www.youtube-nocookie.com/embed/${videoId(link)}?autoplay=1`}
            allow="autoplay; encrypted-media; fullscreen"
            referrerPolicy="strict-origin-when-cross-origin"
          />
        </dialog>
      )}
    </>
  );
}
