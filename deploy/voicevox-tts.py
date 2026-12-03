"""Serve the Open WebUI speech endpoints backed by a private VOICEVOX engine."""

import http.client
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import BoundedSemaphore
from urllib.parse import urlencode


VOICE = "metan"
CREDIT = "VOICEVOX:四国めたん"
SPEAKER = 2
MAX_BODY = 16 * 1024
MAX_TEXT = 1000
MAX_AUDIO = 24 * 1024 * 1024
SYNTHESIS_SLOTS = BoundedSemaphore(2)


def engine_request(method, path, limit, *, body=None, timeout=40):
    connection = http.client.HTTPConnection("voicevox", 50021, timeout=timeout)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        connection.request(method, path, body=body, headers=headers)
        with connection.getresponse() as response:
            payload = response.read(limit + 1)
            if response.status != 200 or len(payload) > limit:
                raise ValueError("Unexpected VOICEVOX response.")
            return payload
    finally:
        connection.close()


class SpeechHandler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, _format, *_args):
        # The engine's query string contains the text being read aloud.
        pass

    def respond(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, payload):
        self.respond(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json")

    def reject(self, status, message):
        self.send_json(status, {"error": {"message": message}})

    def do_GET(self):
        if self.path == "/health":
            try:
                engine_request("GET", "/version", 1024, timeout=3)
            except (OSError, http.client.HTTPException, ValueError):
                self.reject(503, "VOICEVOX is unavailable.")
            else:
                self.send_json(200, {"status": "ok"})
        elif self.path == "/v1/audio/voices":
            self.send_json(200, {"voices": [{"id": VOICE, "name": CREDIT}]})
        else:
            self.reject(404, "Unknown endpoint.")

    def do_POST(self):
        if self.path != "/v1/audio/speech":
            self.reject(404, "Unknown endpoint.")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if not 1 <= length <= MAX_BODY:
            self.reject(413 if length > MAX_BODY else 400, "A request body up to 16 KiB is required.")
            return
        try:
            data = json.loads(self.rfile.read(length))
            text = data.get("input")
            speed = data.get("speed", 1)
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_TEXT:
                raise ValueError
            if data.get("model", "voicevox") != "voicevox" or data.get("voice", VOICE) != VOICE:
                raise ValueError
            if data.get("response_format", "wav") != "wav" or type(speed) not in {int, float}:
                raise ValueError
            if not 0.25 <= speed <= 4:
                raise ValueError
            query = urlencode({"text": text.strip(), "speaker": SPEAKER})
        except (ValueError, AttributeError, OSError):
            self.reject(400, "Use model voicevox, voice metan, WAV, and 1–1000 characters.")
            return
        if not SYNTHESIS_SLOTS.acquire(timeout=10):
            self.reject(503, "VOICEVOX is busy.")
            return
        try:
            settings = json.loads(engine_request("POST", "/audio_query?" + query, 512 * 1024, body=b""))
            settings["speedScale"] = speed
            wav = engine_request(
                "POST", f"/synthesis?speaker={SPEAKER}", MAX_AUDIO, body=json.dumps(settings).encode()
            )
            if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
                raise ValueError("Unexpected VOICEVOX audio format.")
        except (OSError, http.client.HTTPException, ValueError, TypeError):
            self.reject(502, "VOICEVOX could not generate audio.")
            return
        finally:
            SYNTHESIS_SLOTS.release()
        self.respond(200, wav, "audio/wav")


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8000), SpeechHandler) as server:
        server.serve_forever()
