"""Smoke-test actual Japanese audio through the local VOICEVOX adapter."""

import io
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import wave


url = "http://127.0.0.1:8000/v1/audio"
with urlopen(url + "/voices", timeout=4) as response:
    assert json.load(response)["voices"] == [{"id": "metan", "name": "VOICEVOX:四国めたん"}]


def synthesize(**overrides):
    payload = {
        "input": "日本語の読み上げテストです。",
        "voice": "metan",
        "model": "voicevox",
        "response_format": "wav",
        **overrides,
    }
    request = Request(url + "/speech", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    return urlopen(request, timeout=90)


with synthesize() as response:
    assert response.headers.get_content_type() == "audio/wav"
    with wave.open(io.BytesIO(response.read())) as audio:
        assert audio.getframerate() == 24000 and audio.getnchannels() == 1
        assert audio.getnframes() > audio.getframerate() // 4, "Expected audible Japanese speech."

for invalid in ({"input": "　 "}, {"input": "あ" * 1001}, {"voice": "missing"}, {"response_format": "mp3"}):
    try:
        with synthesize(**invalid):
            raise AssertionError("Invalid speech request was accepted.")
    except HTTPError as error:
        assert error.code == 400, error.code
print("VOICEVOX generated valid 24 kHz mono Japanese audio.")
