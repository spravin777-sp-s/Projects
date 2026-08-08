"""Community & Knowledge Layer service (spec Part J.2).

Deliberately lightweight — a focused forum, not a social network. Regional
groups, Q&A threads, harvest/success posts, expert-verified answers pinned
above the rest. Moderation routes into the Admin OS moderation tools (Part L.1).

This is the one place farmers DO see each other's contributions (that's the
point). But a farmer's private farm/financial data is never auto-included —
only what the farmer explicitly posts.
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models.community import (
    COMMUNITY_POST_TYPES,
    CommunityGroup,
    CommunityPost,
    CommunityReply,
)
from app.models.user import User


def _author_name(uid):
    user = db.session.get(User, uid)
    return user.name if user else "Unknown"


def list_groups(region=None):
    q = CommunityGroup.query
    if region:
        q = q.filter(CommunityGroup.region_label.ilike(f"%{region}%"))
    return q.order_by(CommunityGroup.member_count.desc()).all()


def get_group(group_id):
    return db.session.get(CommunityGroup, group_id)


def list_posts(group_id=None, post_type=None, crop=None, region=None, page=1, per_page=20):
    q = CommunityPost.query.filter_by(status="visible")
    if group_id:
        q = q.filter_by(group_id=group_id)
    if post_type and post_type in COMMUNITY_POST_TYPES:
        q = q.filter_by(post_type=post_type)
    if crop:
        q = q.filter_by(crop_name=crop)
    if region:
        q = q.filter(CommunityPost.region_label.ilike(f"%{region}%"))
    total = q.count()
    # Pin expert-verified and pinned posts first, then most recent
    posts = (
        q.order_by(CommunityPost.pinned.desc(), CommunityPost.has_expert_verified_reply.desc(),
                   CommunityPost.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return posts, total


def get_post(post_id, increment_view=False):
    post = db.session.get(CommunityPost, post_id)
    if not post:
        return None
    if increment_view and post.status == "visible":
        post.view_count = (post.view_count or 0) + 1
        db.session.commit()
    return post


def create_post(author_uid, payload):
    post_type = payload.get("post_type", "question")
    if post_type not in COMMUNITY_POST_TYPES:
        post_type = "question"
    post = CommunityPost(
        author_id=author_uid,
        group_id=payload.get("group_id"),
        post_type=post_type,
        title=payload.get("title", ""),
        body=payload.get("body"),
        crop_name=payload.get("crop_name"),
        region_label=payload.get("region_label"),
        status="visible",
    )
    db.session.add(post)
    db.session.commit()
    return post


def list_replies(post_id):
    post = db.session.get(CommunityPost, post_id)
    if not post:
        return []
    # Expert-verified replies first, then by upvotes, then recency
    return sorted(
        [r for r in post.replies if r.status == "visible"],
        key=lambda r: (r.is_expert_verified, r.upvotes, r.created_at),
        reverse=True,
    )


def create_reply(post_id, author_uid, payload, author_role="farmer"):
    post = db.session.get(CommunityPost, post_id)
    if not post or post.status != "visible":
        return None, "post_not_found"
    is_expert = author_role in ("expert", "admin")
    reply = CommunityReply(
        post_id=post_id,
        author_id=author_uid,
        body=payload.get("body", ""),
        author_role=author_role,
        is_expert_verified=is_expert,
        status="visible",
    )
    db.session.add(reply)
    post.reply_count = (post.reply_count or 0) + 1
    if is_expert:
        post.has_expert_verified_reply = True
    db.session.commit()
    return reply, None


def upvote_post(post_id):
    post = db.session.get(CommunityPost, post_id)
    if not post:
        return None
    post.upvotes = (post.upvotes or 0) + 1
    db.session.commit()
    return post


def upvote_reply(reply_id):
    reply = db.session.get(CommunityReply, reply_id)
    if not reply:
        return None
    reply.upvotes = (reply.upvotes or 0) + 1
    db.session.commit()
    return reply


def moderate_post(post_id, admin_uid, action, note=None):
    """Admin moderation: hide/unhide/pin a post."""
    post = db.session.get(CommunityPost, post_id)
    if not post:
        return None
    if action == "hide":
        post.status = "hidden"
    elif action == "unhide":
        post.status = "visible"
    elif action == "pin":
        post.pinned = True
    elif action == "unpin":
        post.pinned = False
    post.moderated_by = admin_uid
    if note:
        post.moderation_note = note
    db.session.commit()
    return post


def moderate_reply(reply_id, admin_uid, action):
    """Admin moderation: hide/unhide a reply."""
    reply = db.session.get(CommunityReply, reply_id)
    if not reply:
        return None
    if action == "hide":
        reply.status = "hidden"
    elif action == "unhide":
        reply.status = "visible"
    reply.moderated_by = admin_uid
    db.session.commit()
    return reply
