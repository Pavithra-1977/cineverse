import { useMutation, useQuery } from "@tanstack/react-query";
import { MessageCircleQuestion, X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useChosenCity } from "@/components/CityPicker";
import { ErrorState, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { useMe } from "@/lib/queries";
import type { ChatAnswer } from "@/lib/types";
import { useSession } from "@/stores/session";
import { ChatCard } from "./ChatCard";

const STARTERS = ["What's showing today?", "Which theatres are in my city?", "What are the cheapest tickets tonight?"];

interface Turn {
  question: string;
  answer: ChatAnswer;
}

/** The button in the top bar and the panel it opens. Vendors and administrators don't see it. */
export function Assistant() {
  const userId = useSession((state) => state.userId);
  const me = useMe();
  const [open, setOpen] = useState(false);
  if (userId && me.data?.role !== "USER") return null;
  return (
    <>
      <button type="button" className="ask-button" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <MessageCircleQuestion size={20} aria-hidden /> Ask
      </button>
      {/* The key empties the chat when someone else logs in on this computer. */}
      <ChatPanel key={userId} open={open} loggedIn={Boolean(userId)} onClose={() => setOpen(false)} />
    </>
  );
}

function ChatPanel({ open, loggedIn, onClose }: { open: boolean; loggedIn: boolean; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const { city } = useChosenCity();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const status = useQuery({
    queryKey: ["chat"],
    queryFn: ({ signal }) => api<{ available: boolean }>("/chat", { signal }),
    enabled: open && loggedIn,
  });
  const ask = useMutation({
    mutationFn: (question: string) =>
      api<ChatAnswer>("/chat", {
        method: "POST",
        body: { question, city_id: city?.id, conversation_id: turns.at(-1)?.answer.conversation_id },
      }),
    onSuccess: (answer, question) => setTurns((before) => [...before, { question, answer }]),
    // Puts the words back, so nobody has to type them again.
    onError: (_, question) => setDraft((typed) => typed || question),
  });

  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);

  useEffect(() => {
    // Brings a new question or answer into view.
    log.current?.lastElementChild?.scrollIntoView({ block: "start" });
  }, [turns.length, ask.isPending]);

  function send(question: string) {
    if (!question.trim() || ask.isPending) return;
    setDraft("");
    ask.mutate(question.trim());
    // The pressed button goes away, so move the keyboard to where the answer will appear.
    if (document.activeElement?.tagName === "BUTTON") log.current?.focus();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    send(draft);
  }

  return (
    <dialog ref={dialog} className="chat" aria-labelledby="chat-title" onClose={onClose}>
      <div className="chat__head">
        <h2 id="chat-title">Ask CineVerse</h2>
        <button type="button" className="button button--quiet" onClick={onClose}>
          <X size={20} aria-hidden /> Close
        </button>
      </div>
      {!loggedIn ? (
        <div className="chat__log">
          <p>Log in to ask about movies, theatres, show times, prices and free seats.</p>
          <Link to="/login" className="button" onClick={onClose}>
            Log in to ask
          </Link>
        </div>
      ) : status.isError ? (
        <ErrorState error={status.error} onRetry={status.refetch} />
      ) : !status.data ? (
        <Skeleton lines={3} />
      ) : !status.data.available ? (
        <div className="chat__log">
          <p>The assistant isn't switched on yet. You can still find everything yourself:</p>
          <p>
            <Link to="/movies" onClick={onClose}>
              Search movies
            </Link>
          </p>
          <p>
            <Link to="/theatres" onClick={onClose}>
              Find a theatre
            </Link>
          </p>
        </div>
      ) : (
        <>
          <div ref={log} className="chat__log" tabIndex={0} role="log" aria-label="Your chat">
            {turns.length === 0 && !ask.isPending && (
              <div>
                <p>
                  Ask about movies, theatres, show times, prices and free seats
                  {city ? ` in ${city.name}` : ". Choose your city first for better answers"}.
                </p>
                {STARTERS.map((question) => (
                  <button key={question} type="button" className="chat__starter" onClick={() => send(question)}>
                    {question}
                  </button>
                ))}
              </div>
            )}
            {turns.map(({ question, answer }, index) => (
              // Turns are only ever added at the end, so their place is a steady key.
              <article key={index}>
                <Asked>{question}</Asked>
                <p className="chat__answer">
                  <span className="visually-hidden">CineVerse: </span>
                  {answer.text}
                </p>
                {answer.cards.length > 0 && (
                  <ul className="chat__cards">
                    {answer.cards.map((card) => (
                      <li key={card.id}>
                        <ChatCard card={card} onOpen={onClose} />
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
            {ask.isPending && (
              <article>
                <Asked>{ask.variables}</Asked>
                <p className="chat__wait">Looking it up…</p>
              </article>
            )}
          </div>
          <form onSubmit={submit}>
            <div role="alert">{ask.isError && <p className="form-error">{messageOf(ask.error)}</p>}</div>
            <label htmlFor="chat-question">Your question</label>
            <div className="chat__send">
              <input
                id="chat-question"
                value={draft}
                maxLength={500}
                autoComplete="off"
                onChange={(event) => setDraft(event.target.value)}
              />
              <button type="submit" className="button" disabled={ask.isPending || !draft.trim()}>
                Ask
              </button>
            </div>
            <p className="field__note">
              An AI writes the replies. The cards come straight from our listings. Don't type personal or payment
              details.
            </p>
          </form>
        </>
      )}
    </dialog>
  );
}

const Asked = ({ children }: { children: string }) => (
  <p className="chat__asked">
    <span className="visually-hidden">You: </span>
    {children}
  </p>
);
