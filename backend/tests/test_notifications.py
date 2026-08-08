from app.extensions import db as _db
from app.models.task import Notification
from tests.conftest import auth_headers


def _seed_notification(app, owner_id, title="Rain alert", priority="high", is_read=False):
    with app.app_context():
        n = Notification(owner_id=owner_id, title=title, category="weather", priority=priority, is_read=is_read)
        _db.session.add(n)
        _db.session.commit()
        return n.id


def test_list_notifications(client, app):
    headers, user = auth_headers(client, phone="9000000011")
    _seed_notification(app, user["id"], "First", "high")
    _seed_notification(app, user["id"], "Second", "info", is_read=True)

    res = client.get("/api/notifications", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert len(data["notifications"]) == 2
    assert data["unread_count"] == 1


def test_unread_filter(client, app):
    headers, user = auth_headers(client, phone="9000000012")
    _seed_notification(app, user["id"], "Unread", "high", is_read=False)
    _seed_notification(app, user["id"], "Read", "info", is_read=True)

    res = client.get("/api/notifications?unread=1", headers=headers)
    notifs = res.get_json()["notifications"]
    assert len(notifs) == 1
    assert notifs[0]["title"] == "Unread"


def test_mark_read(client, app):
    headers, user = auth_headers(client, phone="9000000013")
    nid = _seed_notification(app, user["id"], "Mark me", "medium")

    res = client.post(f"/api/notifications/{nid}/read", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["notification"]["is_read"] is True

    res = client.get("/api/notifications", headers=headers)
    assert res.get_json()["unread_count"] == 0


def test_mark_all_read(client, app):
    headers, user = auth_headers(client, phone="9000000014")
    _seed_notification(app, user["id"], "A", "high")
    _seed_notification(app, user["id"], "B", "medium")

    res = client.post("/api/notifications/read-all", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["marked_read"] is True

    res = client.get("/api/notifications", headers=headers)
    assert res.get_json()["unread_count"] == 0
