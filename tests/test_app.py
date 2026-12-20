import io
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402
from render import make_vcard, render_card  # noqa: E402

DATA = {
    "name": "Shiboshree Roy", "title": "Founder & Software Engineer",
    "company": "Qodora Software Solution Service Ltd.",
    "phone": "+880 1810-395960", "email": "shiboshreeroy.dev@gmail.com",
    "website": "github.com/shiboshreeroydev", "address": "Dhaka, Bangladesh",
    "linkedin": "linkedin.com/in/shiboshree-roy", "github": "github.com/shiboshreeroydev",
    "twitter": "", "facebook": "", "tagline": "Your Vision, Our Technology",
    "theme": "gold", "custom_color": "#d4af37", "layout": "classic",
}


@pytest.fixture()
def client(tmp_path):
    app = create_app({
        "TESTING": True,
        "UPLOAD_DIR": str(tmp_path / "uploads"),
        "GENERATED_DIR": str(tmp_path / "generated"),
        "DB_PATH": str(tmp_path / "recent.db"),
        "SECRET_KEY": "test-secret",
    })
    with app.test_client() as c:
        c.get("/")
        with c.session_transaction() as s:
            c.csrf = s["csrf_token"]
        yield c


def post_generate(client, **overrides):
    data = dict(DATA, csrf_token=client.csrf)
    data.update(overrides)
    return client.post("/generate", data=data, content_type="multipart/form-data")


def test_index_ok(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Business Card" in r.data
    assert b"Customize Your Card" in r.data
    assert b"Recent Cards" in r.data


def test_generate_png_dimensions_and_pdf(client):
    r = post_generate(client)
    assert r.status_code == 200, r.data
    out = r.get_json()
    png = client.get(out["png_url"])
    assert png.status_code == 200
    img = Image.open(io.BytesIO(png.data))
    assert img.format == "PNG" and img.size == (1050, 600)
    assert round(img.info["dpi"][0]) == 300
    pdf = client.get(out["pdf_url"])
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")


@pytest.mark.parametrize("theme", ["gold", "black", "blue", "purple", "green", "custom"])
def test_theme_variants(client, theme):
    r = post_generate(client, theme=theme, custom_color="#12ab34")
    assert r.status_code == 200, r.data


@pytest.mark.parametrize("layout", ["classic", "centered", "minimal"])
def test_layout_variants_render(layout):
    img = render_card(dict(DATA, layout=layout))
    assert img.size == (1050, 600)


def test_photo_upload(client):
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (30, 90, 160)).save(buf, "PNG")
    buf.seek(0)
    r = post_generate(client, photo=(buf, "me.png"))
    assert r.status_code == 200, r.data


def test_bad_image_rejected(client):
    r = post_generate(client, photo=(io.BytesIO(b"not an image"), "me.png"))
    assert r.status_code == 400
    r = post_generate(client, photo=(io.BytesIO(b"x"), "me.exe"))
    assert r.status_code == 400


def test_validation_errors(client):
    assert post_generate(client, name="").status_code == 400
    assert post_generate(client, email="not-an-email").status_code == 400
    assert post_generate(client, theme="custom", custom_color="red").status_code == 400


def test_csrf_required(client):
    data = dict(DATA)  # no csrf token
    r = client.post("/generate", data=data, content_type="multipart/form-data")
    assert r.status_code == 400


def test_recent_save_list_load_delete(client):
    out = post_generate(client).get_json()
    recent = client.get("/api/recent").get_json()["recent"]
    assert len(recent) == 1 and recent[0]["id"] == out["id"]
    loaded = client.get(f"/api/recent/{out['id']}").get_json()["data"]
    assert loaded["name"] == "Shiboshree Roy"
    r = client.post(f"/recent/{out['id']}/delete", data={"csrf_token": client.csrf})
    assert r.status_code == 200
    assert client.get("/api/recent").get_json()["recent"] == []
    assert client.get(out["png_url"]).status_code == 404


def test_download_path_traversal_blocked(client):
    assert client.get("/download/../../etc/passwd").status_code in (404, 308)
    assert client.get("/download/0123456789abcdef/png").status_code == 404


def test_vcard_content():
    v = make_vcard(DATA)
    assert "FN:Shiboshree Roy" in v
    assert "TEL;TYPE=CELL:+880 1810-395960" in v
    assert "URL:https://github.com/shiboshreeroydev" in v
