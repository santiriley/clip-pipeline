import math
import subprocess

import pytest

from capmap import qa

BLACK_LOG = """[blackdetect @ 0x1] black_start:0 black_end:0.08 black_duration:0.08
[blackdetect @ 0x1] black_start:4.2 black_end:4.9 black_duration:0.7"""

SIL_LOG = """[silencedetect @ 0x2] silence_start: -0.01
[silencedetect @ 0x2] silence_end: 0.4 | silence_duration: 0.41
[silencedetect @ 0x2] silence_start: 12.5
[silencedetect @ 0x2] silence_end: 13.6 | silence_duration: 1.1
[silencedetect @ 0x2] silence_start: 48.7"""

EBU_LOG = """[Parsed_ebur128_0 @ 0x3] t: 0.1 TARGET:-23 LUFS M: -120.7 S: -120.7 I: -70.0 LUFS LRA: 0.0 LU FTPK: -inf dBFS TPK: -inf dBFS
[Parsed_ebur128_0 @ 0x3] Summary:

  Integrated loudness:
    I:         -14.3 LUFS
    Threshold: -24.4 LUFS

  True peak:
    Peak:       -1.1 dBFS"""


def test_parsers():
    assert qa.black_spans(BLACK_LOG) == [(0.0, 0.08), (4.2, 4.9)]
    assert qa.silence_spans(SIL_LOG, 50.0) == [(0.0, 0.4), (12.5, 13.6), (48.7, 50.0)]
    assert qa.loudness(EBU_LOG) == (-14.3, -1.1)
    assert qa.loudness("Peak:       -inf dBFS")[1] == -math.inf
    assert qa.loudness("") == (None, None)


def test_issues_skip_the_edges_and_flag_the_middle():
    s = qa.settings({})
    rep = {"duration": 50.0, "black": [(4.2, 4.9)], "silence": [(0.0, 0.4), (12.5, 13.6), (48.7, 50.0)],
           "lufs": -18.5, "true_peak": -1.1}
    issues = qa.issues_for(rep, s)
    assert issues == ["black frames 4.2-4.9 s", "silence 12.5-13.6 s", "loudness -18.5 LUFS, target -14"]
    clean = {**rep, "black": [], "silence": [(0.0, 0.4)], "lufs": -14.4}
    assert qa.issues_for(clean, s) == []


def test_off_or_without_ffmpeg_returns_none(tmp_path):
    assert qa.run({"qa": {"enabled": False}}, tmp_path / "x.mp4") is None


@pytest.mark.skipif(not qa.available(), reason="needs ffmpeg")
def test_real_video_with_a_hole_and_dead_air(tmp_path):
    video = tmp_path / "t.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=duration=6:size=160x120:rate=10",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
        "-vf", "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,4,4.6)'",
        "-af", "volume=enable='between(t,2.5,3.6)':volume=0",
        "-pix_fmt", "yuv420p", "-shortest", str(video)], check=True)
    rep = qa.report(video, {})
    assert any(4.0 <= a <= 4.2 for a, _ in rep["black"])
    assert any(2.4 <= a <= 2.7 and 3.5 <= b <= 3.8 for a, b in rep["silence"])
    assert rep["lufs"] is not None and not rep["ok"]
    sheet = qa.contact_sheet(video, tmp_path / "sheet.png")
    assert sheet.exists() and sheet.stat().st_size > 0
