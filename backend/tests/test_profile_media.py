import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.user import User, UserRole
from app.security.passwords import hash_password
from app.services.video import to_embed_url


@pytest.mark.parametrize(
    ("url", "embed"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=5", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
        ("https://rutube.ru/video/0123456789abcdef0123456789abcdef/", "https://rutube.ru/play/embed/0123456789abcdef0123456789abcdef"),
        ("https://vk.com/video-12345_678", "https://vk.com/video_ext.php?oid=-12345&id=678"),
        ("https://vkvideo.ru/video-12345_678", "https://vk.com/video_ext.php?oid=-12345&id=678"),
        ("https://evil.example/watch?v=dQw4w9WgXcQ", None),
        ("javascript:alert(1)", None),
    ],
)
def test_video_embed_url(url: str, embed: str | None) -> None:
    assert to_embed_url(url) == embed


@pytest.fixture
def media_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _admin_and_profile(db: Session) -> PsychologistProfile:
    db.add(User(email="admin@example.ru", password_hash=hash_password("admin-password-1"), role=UserRole.ADMIN))
    psy = User(email="psy@example.ru", password_hash=hash_password("psy-password-12"), role=UserRole.PSYCHOLOGIST)
    db.add(psy)
    db.flush()
    profile = PsychologistProfile(
        user_id=psy.id, slug="anna", display_name="Анна", price_rub=3000, formats=["online"],
        neighborhood="Центр", exact_address="ул. 1", status=ProfileStatus.PUBLISHED,
    )
    db.add(profile)
    db.commit()
    return profile


def _login(client: TestClient) -> None:
    assert client.post("/api/v1/auth/login", json={"email": "admin@example.ru", "password": "admin-password-1"}).status_code == 200


def _jpeg(size: tuple[int, int] = (1600, 1200)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "green").save(buffer, "JPEG")
    return buffer.getvalue()


def test_upload_photo_is_resized_and_public(client: TestClient, db_session: Session, media_dir: Path) -> None:
    profile = _admin_and_profile(db_session)
    _login(client)
    response = client.post(
        f"/api/v1/admin/psychologists/{profile.user_id}/photo",
        files={"file": ("me.jpg", _jpeg(), "image/jpeg")},
    )
    assert response.status_code == 200, response.text
    photo_url = response.json()["photo_url"]
    assert photo_url.startswith("/api/v1/media/psychologists/") and photo_url.endswith(".webp")

    stored = client.get(photo_url)
    assert stored.status_code == 200
    assert max(Image.open(io.BytesIO(stored.content)).size) <= 800

    public = client.get("/api/v1/public/psychologists/anna").json()
    assert public["photo_url"] == photo_url
    assert client.get("/api/v1/public/psychologists").json()[0]["photo_url"] == photo_url


def test_replacing_and_deleting_photo_removes_old_file(client: TestClient, db_session: Session, media_dir: Path) -> None:
    profile = _admin_and_profile(db_session)
    _login(client)
    url = f"/api/v1/admin/psychologists/{profile.user_id}/photo"
    first = client.post(url, files={"file": ("a.jpg", _jpeg(), "image/jpeg")}).json()["photo_url"]
    second = client.post(url, files={"file": ("b.jpg", _jpeg(), "image/jpeg")}).json()["photo_url"]
    assert first != second
    assert client.get(first).status_code == 404
    assert client.delete(url).json()["photo_url"] is None
    assert client.get(second).status_code == 404


def test_rejects_non_image_upload(client: TestClient, db_session: Session, media_dir: Path) -> None:
    profile = _admin_and_profile(db_session)
    _login(client)
    response = client.post(
        f"/api/v1/admin/psychologists/{profile.user_id}/photo",
        files={"file": ("x.jpg", b"not an image", "image/jpeg")},
    )
    assert response.status_code == 422


def test_photo_upload_requires_admin(client: TestClient, db_session: Session, media_dir: Path) -> None:
    profile = _admin_and_profile(db_session)
    response = client.post(
        f"/api/v1/admin/psychologists/{profile.user_id}/photo",
        files={"file": ("me.jpg", _jpeg(), "image/jpeg")},
    )
    assert response.status_code == 401


def test_video_url_validated_and_embedded(client: TestClient, db_session: Session, media_dir: Path) -> None:
    profile = _admin_and_profile(db_session)
    _login(client)
    url = f"/api/v1/admin/psychologists/{profile.user_id}"
    assert client.patch(url, json={"video_url": "https://evil.example/v"}).status_code == 422
    assert client.patch(url, json={"video_url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 200
    public = client.get("/api/v1/public/psychologists/anna").json()
    assert public["video_embed_url"] == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert client.patch(url, json={"video_url": None}).json()["video_url"] is None
