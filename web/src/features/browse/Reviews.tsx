import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { FormError, Saved, TextArea } from "@/components/Form";
import { Pager } from "@/components/ListTools";
import { ErrorState, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { longDate } from "@/lib/format";
import { useBrowse } from "@/lib/queries";
import type { MyReview, Page, Review } from "@/lib/types";
import { useSession } from "@/stores/session";

const WORDS = ["Poor", "Fair", "Good", "Very good", "Excellent"];

const Stars = ({ count }: { count: number }) => (
  <span className="stars">
    <span className="visually-hidden">{count} out of 5</span>
    {WORDS.map((word, index) => (
      <Star key={word} size={16} aria-hidden className={index < count ? "stars__on" : ""} />
    ))}
  </span>
);

/** Works for a movie or a theatre. path is "/movies/{id}" or "/theatres/{id}". */
export function Reviews({ path }: { path: string }) {
  const [page, setPage] = useState(1);
  const { data, error, isError, refetch } = useBrowse<Page<Review>>(`${path}/reviews`, { page });
  return (
    <section>
      <h2>Reviews</h2>
      <MyReviewForm path={path} />
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={3} />}
      {data?.total === 0 && <p>No reviews yet.</p>}
      <ul className="reviews">
        {data?.items.map((review) => (
          <li key={review.id}>
            <Stars count={review.rating} /> <strong>{review.author}</strong>{" "}
            <span>{longDate(review.created_at.slice(0, 10))}</span>
            {review.comment && <p>{review.comment}</p>}
          </li>
        ))}
      </ul>
      {data && <Pager page={data.page} size={data.page_size} total={data.total} onPage={setPage} />}
    </section>
  );
}

function MyReviewForm({ path }: { path: string }) {
  const userId = useSession((state) => state.userId);
  const mine = useQuery({
    queryKey: ["my-review", userId, path],
    queryFn: ({ signal }) => api<MyReview>(`${path}/my-review`, { signal }),
    enabled: Boolean(userId),
  });
  if (!userId) {
    return (
      <p>
        <Link to="/login">Log in</Link> to leave a review.
      </p>
    );
  }
  if (mine.isError) return <ErrorState error={mine.error} onRetry={mine.refetch} />;
  if (!mine.data) return null;
  if (!mine.data.allowed) return <p>{mine.data.why_not}</p>;
  return <ReviewForm key={String(mine.data.rating)} path={path} mine={mine.data} />;
}

function ReviewForm({ path, mine }: { path: string; mine: MyReview }) {
  const client = useQueryClient();
  const [rating, setRating] = useState(mine.rating ?? 0);
  const [problem, setProblem] = useState("");
  const refresh = () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ["browse"] }),
      client.invalidateQueries({ queryKey: ["my-review"] }),
    ]);
  const save = useMutation({
    mutationFn: (comment: string) => api(`${path}/reviews`, { method: "POST", body: { rating, comment } }),
    onSuccess: refresh,
  });
  const remove = useMutation({ mutationFn: () => api(`${path}/my-review`, { method: "DELETE" }), onSuccess: refresh });
  const failed = save.error ?? remove.error;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProblem(rating ? "" : "Choose a number of stars.");
    if (rating) save.mutate(String(new FormData(event.currentTarget).get("comment")));
  }

  return (
    <form onSubmit={submit} className="form">
      <fieldset className="star-input">
        <legend>{mine.rating ? "Your rating" : "Rate it"}</legend>
        {WORDS.map((word, index) => (
          <label key={word} title={word}>
            <input
              type="radio"
              name="rating"
              className="visually-hidden"
              checked={rating === index + 1}
              onChange={() => setRating(index + 1)}
            />
            <Star size={30} aria-hidden className={index < rating ? "stars__on" : ""} />
            <span className="visually-hidden">
              {index + 1} {index ? "stars" : "star"}, {word}
            </span>
          </label>
        ))}
      </fieldset>
      <TextArea
        label="Comment (optional)"
        name="comment"
        maxLength={1000}
        defaultValue={mine.comment ?? ""}
        hint="Your first name is shown with your review."
      />
      <FormError>{problem || (failed && messageOf(failed))}</FormError>
      <div className="layout-tools">
        <button type="submit" className="button" disabled={save.isPending}>
          {mine.rating ? "Update review" : "Post review"}
        </button>
        {mine.rating && (
          <button type="button" className="button button--quiet" disabled={remove.isPending} onClick={() => remove.mutate()}>
            Delete my review
          </button>
        )}
      </div>
      <Saved>{save.isSuccess && "Review saved."}</Saved>
    </form>
  );
}
