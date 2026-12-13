from PIL import Image

from capmap.sourceshot import _logo_like


def test_logo_like(tmp_path):
    wide, photo = tmp_path / "w.png", tmp_path / "p.jpg"
    Image.new("RGB", (1200, 300)).save(wide)
    Image.new("RGB", (1200, 630)).save(photo)
    assert _logo_like("https://bookface-images.s3.amazonaws.com/logos/abc.png?x=1", photo)
    assert _logo_like("https://example.com/hero.png", wide)
    assert not _logo_like("https://example.com/og-image.jpg", photo)
