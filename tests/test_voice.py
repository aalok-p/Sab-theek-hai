"""Person A: Polly synthesis, ffmpeg opus conversion and Telegram fallbacks."""

import io
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.common import voice


class FakePolly:
    def __init__(self, payload=b"MP3DATA"):
        self.payload = payload
        self.calls = []

    def synthesize_speech(self, **kwargs):
        self.calls.append(kwargs)
        return {"AudioStream": io.BytesIO(self.payload)}


def test_synthesize_calls_polly_with_hindi_voice():
    fake = FakePolly()
    with patch("boto3.client", return_value=fake) as client:
        audio = voice.synthesize("Namaste Papa", language_code="hi-IN")
    assert audio == b"MP3DATA"
    client.assert_called_once()
    assert client.call_args.args[0] == "polly"
    call = fake.calls[0]
    assert call["Text"] == "Namaste Papa"
    assert call["OutputFormat"] == "mp3"
    assert call["VoiceId"] == "Aditi"


def test_synthesize_honours_voice_override(monkeypatch):
    fake = FakePolly(b"X")
    monkeypatch.setenv("POLLY_VOICE_ID", "Kajal")
    with patch("boto3.client", return_value=fake):
        voice.synthesize("hi")
    assert fake.calls[0]["VoiceId"] == "Kajal"


def test_to_ogg_opus_uses_libopus_over_pipes(monkeypatch):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout=b"OggS-opus", stderr=b"")

    monkeypatch.setattr(voice.subprocess, "run", fake_run)
    result = voice.to_ogg_opus(b"mp3")
    assert result == b"OggS-opus"
    assert captured["kwargs"]["input"] == b"mp3"
    args = captured["args"]
    assert "-c:a" in args and "libopus" in args
    assert args[args.index("-f") + 1] == "ogg"
    assert "pipe:1" in args


def test_to_ogg_opus_raises_on_ffmpeg_failure(monkeypatch):
    monkeypatch.setattr(
        voice.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stdout=b"", stderr=b"boom"),
    )
    with pytest.raises(RuntimeError, match="ffmpeg ogg conversion failed"):
        voice.to_ogg_opus(b"mp3")


def test_send_spoken_prefers_ogg_voice_bubble(monkeypatch):
    sent = []
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: b"MP3")
    monkeypatch.setattr(voice, "to_ogg_opus", lambda audio: b"OGG")
    monkeypatch.setattr(
        voice.telegram,
        "send_voice",
        lambda chat_id, audio, **kw: sent.append((chat_id, audio, kw)) or {},
    )
    result = voice.send_spoken(111, "Namaste", caption="hi", fallback_text="Namaste")
    assert result == "ogg"
    assert sent[0][0] == 111
    assert sent[0][1] == b"OGG"
    assert sent[0][2]["filename"] == "checkin.ogg"
    assert sent[0][2]["mime_type"] == "audio/ogg"
    assert sent[0][2]["caption"] == "hi"


def test_send_spoken_falls_back_to_mp3_voice_when_ffmpeg_missing(monkeypatch):
    sent = []
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: b"MP3")
    monkeypatch.setattr(voice, "to_ogg_opus", lambda audio: (_ for _ in ()).throw(RuntimeError("no ffmpeg")))
    monkeypatch.setattr(
        voice.telegram,
        "send_voice",
        lambda chat_id, audio, **kw: sent.append((audio, kw)) or {},
    )
    result = voice.send_spoken(111, "Namaste")
    assert result == "mp3"
    assert sent == [(b"MP3", {"caption": "", "filename": "checkin.mp3", "mime_type": "audio/mpeg"})]


def test_send_spoken_falls_back_to_audio_attachment(monkeypatch):
    voice_sent = []
    audio_sent = []
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: b"MP3")
    monkeypatch.setattr(voice, "to_ogg_opus", lambda audio: (_ for _ in ()).throw(RuntimeError("no ffmpeg")))
    monkeypatch.setattr(
        voice.telegram,
        "send_voice",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sendVoice rejected")),
    )
    monkeypatch.setattr(
        voice.telegram,
        "send_audio",
        lambda chat_id, audio, **kw: audio_sent.append((chat_id, audio, kw)) or {},
    )
    result = voice.send_spoken(111, "Namaste")
    assert result == "mp3"
    assert voice_sent == []
    assert audio_sent == [(111, b"MP3", {"caption": "", "filename": "checkin.mp3"})]


def test_send_spoken_falls_back_to_script_text_when_voice_send_fails(monkeypatch):
    texts = []
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: b"MP3")
    monkeypatch.setattr(voice, "to_ogg_opus", lambda audio: b"OGG")
    monkeypatch.setattr(
        voice.telegram, "send_voice", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
    )
    monkeypatch.setattr(
        voice.telegram, "send_audio", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
    )
    monkeypatch.setattr(
        voice.telegram,
        "send_message",
        lambda chat_id, text, **kw: texts.append((chat_id, text)),
    )
    result = voice.send_spoken(111, "Namaste", fallback_text="Namaste Papa")
    assert result == "text"
    assert texts == [(111, "Namaste Papa")]


def test_send_spoken_polly_failure_uses_fallback_text(monkeypatch):
    texts = []
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("polly down")))
    monkeypatch.setattr(
        voice.telegram,
        "send_message",
        lambda chat_id, text, **kw: texts.append((chat_id, text)),
    )
    assert voice.send_spoken(111, "Namaste", fallback_text="Namaste Papa") == "text"
    assert texts == [(111, "Namaste Papa")]


def test_send_spoken_without_fallback_raises_when_polly_fails(monkeypatch):
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("polly down")))
    with pytest.raises(RuntimeError):
        voice.send_spoken(111, "Namaste")
