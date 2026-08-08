import { useEffect, useState } from "react";
import { getModerationQueue } from "../../api/endpoints";

export default function AdminModeration() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getModerationQueue()
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load moderation queue"));
  }, []);

  if (error) return <div className="panel"><div className="error">{error}</div></div>;
  if (!data) return <div className="panel"><p className="muted">Loading moderation queue…</p></div>;

  return (
    <div>
      <h1>Moderation Queue</h1>
      <p className="sub muted">Hidden community content (Part L.1)</p>

      <div className="panel">
        <p><strong>{data.count}</strong> hidden item(s)</p>
      </div>

      {data.hidden_posts.length > 0 && (
        <>
          <h2 className="section-title">Hidden Posts</h2>
          {data.hidden_posts.map((p) => (
            <div className="panel" key={p.id}>
              <p><strong>{p.title}</strong></p>
              <p className="muted small">{p.body}</p>
              <p className="muted small">
                Status: {p.status} · {p.created_at ? new Date(p.created_at).toLocaleDateString("en-IN") : ""}
              </p>
            </div>
          ))}
        </>
      )}

      {data.hidden_replies && data.hidden_replies.length > 0 && (
        <>
          <h2 className="section-title">Hidden Replies</h2>
          {data.hidden_replies.map((r) => (
            <div className="panel" key={r.id}>
              <p className="muted small">{r.body}</p>
            </div>
          ))}
        </>
      )}

      {data.count === 0 && (
        <div className="panel"><p className="muted">No hidden content. Community is clean.</p></div>
      )}
    </div>
  );
}
