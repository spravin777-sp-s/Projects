"""Community & Knowledge Layer models (spec Part J.2).

Deliberately lightweight in v1 — a focused forum, not a social network.
Regional groups organized by district or block. Q&A threads, harvest / success
posts, expert-verified answers pinned above the rest. Moderation routes into
the Admin OS moderation tools (Part L.1).

Security (Part N.4): community posts are the one place farmers DO see each
other's contributions — that's the point of a community. But a farmer's private
farm/financial data is never auto-included; only what the farmer explicitly
chooses to post.
"""

from datetime import datetime, timezone

from app.extensions import db

COMMUNITY_POST_TYPES = ("question", "success_story", "harvest_update", "discussion", "advisory")
COMMUNITY_REPLY_STATUSES = ("visible", "hidden", "pending_review")


class CommunityGroup(db.Model):
    """A regional community group, organized by district or block."""
    __tablename__ = "community_groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False)
    region_label = db.Column(db.String(120), nullable=True, index=True)   # district / block
    description = db.Column(db.Text, nullable=True)
    member_count = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    posts = db.relationship("CommunityPost", back_populates="group", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "region_label": self.region_label,
            "description": self.description,
            "member_count": self.member_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CommunityPost(db.Model):
    """A community post — question, success story, harvest update, etc."""
    __tablename__ = "community_posts"

    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    group_id = db.Column(db.Integer, db.ForeignKey("community_groups.id"), nullable=True, index=True)
    post_type = db.Column(db.String(30), nullable=False, default="question", index=True)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=True)
    crop_name = db.Column(db.String(80), nullable=True, index=True)    # tag for filtering
    region_label = db.Column(db.String(120), nullable=True)

    upvotes = db.Column(db.Integer, default=0, nullable=False)
    view_count = db.Column(db.Integer, default=0, nullable=False)
    reply_count = db.Column(db.Integer, default=0, nullable=False)

    # Moderation
    status = db.Column(db.String(20), nullable=False, default="visible", index=True)
    # visible / hidden / pending_review
    moderated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    moderation_note = db.Column(db.Text, nullable=True)

    pinned = db.Column(db.Boolean, default=False, nullable=False)       # admin/expert pinned
    has_expert_verified_reply = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    group = db.relationship("CommunityGroup", back_populates="posts")
    replies = db.relationship("CommunityReply", back_populates="post", cascade="all, delete-orphan")

    def to_dict(self, include_replies=False, author_name=None):
        d = {
            "id": self.id,
            "author_id": self.author_id,
            "author_name": author_name,
            "group_id": self.group_id,
            "post_type": self.post_type,
            "title": self.title,
            "body": self.body,
            "crop_name": self.crop_name,
            "region_label": self.region_label,
            "upvotes": self.upvotes,
            "view_count": self.view_count,
            "reply_count": self.reply_count,
            "status": self.status,
            "pinned": self.pinned,
            "has_expert_verified_reply": self.has_expert_verified_reply,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_replies:
            d["replies"] = [r.to_dict() for r in self.replies]
        return d


class CommunityReply(db.Model):
    """A reply to a community post. Expert-verified replies are pinned/flagged."""
    __tablename__ = "community_replies"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("community_posts.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    upvotes = db.Column(db.Integer, default=0, nullable=False)

    is_expert_verified = db.Column(db.Boolean, default=False, nullable=False)
    author_role = db.Column(db.String(20), nullable=True)   # farmer / expert / admin at time of reply

    status = db.Column(db.String(20), nullable=False, default="visible", index=True)
    moderated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    post = db.relationship("CommunityPost", back_populates="replies")

    def to_dict(self, author_name=None):
        return {
            "id": self.id,
            "post_id": self.post_id,
            "author_id": self.author_id,
            "author_name": author_name,
            "body": self.body,
            "upvotes": self.upvotes,
            "is_expert_verified": self.is_expert_verified,
            "author_role": self.author_role,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
