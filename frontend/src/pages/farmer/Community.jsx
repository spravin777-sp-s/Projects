import { useEffect, useState, useCallback } from "react";
import {
  listCommunityPosts, getCommunityPost, createCommunityPost,
  upvoteCommunityPost, createCommunityReply, upvoteCommunityReply,
} from "../../api/endpoints";

const POST_TYPES = ["question", "success_story", "harvest_update", "discussion", "advisory"];
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—");

export default function Community() {
  const [view, setView] = useState("list");
  const [selectedId, setSelectedId] = useState(null);
  const [filter, setFilter] = useState({ post_type: "", crop: "" });
  const [showForm, setShowForm] = useState(false);

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Community</h1>
          <p className="page-sub">Regional Q&A, harvest updates, and success stories. Expert-verified answers pinned first.</p>
        </div>
      </div>
      <div className="epi-note">
        A focused farming forum — not a social network. Only post what you're comfortable sharing publicly.
      </div>
      {view === "list" && (
        <PostsList
          filter={filter}
          setFilter={setFilter}
          onSelect={(id) => { setSelectedId(id); setView("detail"); }}
          showForm={showForm}
          setShowForm={setShowForm}
        />
      )}
      {view === "detail" && (
        <PostDetail id={selectedId} onBack={() => setView("list")} />
      )}
    </div>
  );
}

function PostsList({ filter, setFilter, onSelect, showForm, setShowForm }) {
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ title: "", body: "", post_type: "question", crop_name: "" });

  const load = useCallback(() => {
    setLoading(true);
    const params = {};
    if (filter.post_type) params.post_type = filter.post_type;
    if (filter.crop) params.crop = filter.crop;
    listCommunityPosts(params)
      .then((d) => setPosts(d.posts))
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await createCommunityPost({
      title: form.title,
      body: form.body,
      post_type: form.post_type,
      crop_name: form.crop_name || undefined,
    });
    setForm({ title: "", body: "", post_type: "question", crop_name: "" });
    setShowForm(false);
    load();
  };

  const handleUpvote = async (id) => {
    await upvoteCommunityPost(id);
    load();
  };

  return (
    <div>
      <div className="filter-row mb">
        <select value={filter.post_type} onChange={(e) => setFilter({ ...filter, post_type: e.target.value })}>
          <option value="">All types</option>
          {POST_TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}
        </select>
        <input
          placeholder="Filter by crop…"
          value={filter.crop}
          onChange={(e) => setFilter({ ...filter, crop: e.target.value })}
        />
        <button className="btn-primary" onClick={() => setShowForm(!showForm)}>+ New post</button>
      </div>
      {showForm && (
        <form className="card mb" onSubmit={handleCreate}>
          <div className="mt">
            <label className="field-label">Post type</label>
            <select value={form.post_type} onChange={(e) => setForm({ ...form, post_type: e.target.value })}>
              {POST_TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}
            </select>
          </div>
          <div className="mt">
            <label className="field-label">Title</label>
            <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          </div>
          <div className="mt">
            <label className="field-label">Body</label>
            <textarea value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} rows={4} />
          </div>
          <div className="mt">
            <label className="field-label">Crop tag (optional)</label>
            <input value={form.crop_name} onChange={(e) => setForm({ ...form, crop_name: e.target.value })} placeholder="e.g. tomato" />
          </div>
          <button type="submit" className="btn-primary mt">Post</button>
        </form>
      )}
      {loading && <p className="muted">Loading posts…</p>}
      {!loading && posts.length === 0 && <p className="muted">No posts yet. Be the first to share!</p>}
      {posts.map((p) => (
        <div key={p.id} className="card mb post-card" onClick={() => onSelect(p.id)}>
          <div className="card-head">
            <h3>
              {p.pinned && <span className="badge badge-info mr">📌 Pinned</span>}
              {p.has_expert_verified_reply && <span className="badge badge-ok mr">✓ Expert verified</span>}
              {p.title}
            </h3>
            <span className="badge badge-info">{p.post_type.replace(/_/g, " ")}</span>
          </div>
          {p.body && <p className="muted clamp">{p.body}</p>}
          <div className="post-meta">
            <span>by {p.author_name}</span>
            <span>{fmtDate(p.created_at)}</span>
            {p.crop_name && <span className="badge badge-info">{p.crop_name}</span>}
            <span>▲ {p.upvotes}</span>
            <span>💬 {p.reply_count}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function PostDetail({ id, onBack }) {
  const [post, setPost] = useState(null);
  const [replies, setReplies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [replyBody, setReplyBody] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    getCommunityPost(id)
      .then((d) => { setPost(d.post); setReplies(d.replies); })
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const handleReply = async (e) => {
    e.preventDefault();
    await createCommunityReply(id, replyBody);
    setReplyBody("");
    load();
  };

  const handleUpvotePost = async () => {
    await upvoteCommunityPost(id);
    load();
  };

  const handleUpvoteReply = async (rid) => {
    await upvoteCommunityReply(rid);
    load();
  };

  if (loading) return <p className="muted">Loading…</p>;
  if (!post) return <p className="muted">Post not found.</p>;

  return (
    <div>
      <button className="btn-ghost mb" onClick={onBack}>← Back to posts</button>
      <div className="card mb">
        <div className="card-head">
          <h3>{post.title}</h3>
          <span className="badge badge-info">{post.post_type.replace(/_/g, " ")}</span>
        </div>
        {post.body && <p>{post.body}</p>}
        <div className="post-meta">
          <span>by {post.author_name}</span>
          <span>{fmtDate(post.created_at)}</span>
          {post.crop_name && <span className="badge badge-info">{post.crop_name}</span>}
          <button className="btn-ghost" onClick={handleUpvotePost}>▲ {post.upvotes}</button>
          <span>👁 {post.view_count}</span>
        </div>
      </div>
      <h3 className="page-title">{replies.length} replies</h3>
      {replies.map((r) => (
        <div key={r.id} className={"card mb reply" + (r.is_expert_verified ? " expert-reply" : "")}>
          {r.is_expert_verified && <span className="badge badge-ok mb">✓ Expert verified</span>}
          <p>{r.body}</p>
          <div className="post-meta">
            <span>by {r.author_name}{r.author_role ? ` (${r.author_role})` : ""}</span>
            <span>{fmtDate(r.created_at)}</span>
            <button className="btn-ghost" onClick={() => handleUpvoteReply(r.id)}>▲ {r.upvotes}</button>
          </div>
        </div>
      ))}
      <form className="card" onSubmit={handleReply}>
        <label className="field-label">Your reply</label>
        <textarea value={replyBody} onChange={(e) => setReplyBody(e.target.value)} rows={3} required />
        <button type="submit" className="btn-primary mt">Post reply</button>
      </form>
    </div>
  );
}
