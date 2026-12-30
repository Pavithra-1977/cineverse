/** The movie's poster, or a simple title card when it has none. */
export function Poster({ title, url }: { title: string; url: string | null }) {
  if (url) return <img className="poster" src={url} alt={`${title} poster`} loading="lazy" decoding="async" />;
  return (
    <div className="poster poster--blank" aria-hidden>
      {title}
    </div>
  );
}
