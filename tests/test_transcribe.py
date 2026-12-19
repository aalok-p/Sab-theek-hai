"""Person A: S3 -> Transcribe -> cleanup with fakes (no AWS calls)."""

import io
import json

import pytest

from src.common import transcribe


class ConflictError(Exception):
    response = {"Error": {"Code": "ConflictException"}}


class FakeS3:
    def __init__(self, transcript_key=None, transcript_text="seene mein dard hai"):
        self.objects = {}
        self.puts = []
        self.deleted = []
        self.gets = []
        if transcript_key is not None:
            payload = {
                "jobName": "x",
                "results": {"transcripts": [{"transcript": transcript_text}]},
            }
            self.objects[transcript_key] = json.dumps(payload).encode()

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        self.objects[kwargs["Key"]] = kwargs["Body"]

    def get_object(self, **kwargs):
        self.gets.append(kwargs)
        return {"Body": io.BytesIO(self.objects[kwargs["Key"]])}

    def delete_object(self, **kwargs):
        self.deleted.append(kwargs["Key"])
        self.objects.pop(kwargs["Key"], None)


class FakeTranscribe:
    def __init__(self, statuses=None, start_errors=None):
        self.statuses = list(statuses or ["IN_PROGRESS", "COMPLETED"])
        self.start_errors = list(start_errors or [])
        self.starts = []
        self.deleted_jobs = []
        self.polls = 0

    def start_transcription_job(self, **kwargs):
        self.starts.append(kwargs)
        if self.start_errors:
            error = self.start_errors.pop(0)
            if error:
                raise error

    def get_transcription_job(self, **kwargs):
        self.polls += 1
        status = self.statuses.pop(0) if self.statuses else "COMPLETED"
        detail = {"TranscriptionJobName": kwargs["TranscriptionJobName"], "TranscriptionJobStatus": status}
        if status == "FAILED":
            detail["FailureReason"] = "audio too noisy"
        return {"TranscriptionJob": detail}

    def delete_transcription_job(self, **kwargs):
        self.deleted_jobs.append(kwargs["TranscriptionJobName"])


def _patched_env(monkeypatch):
    monkeypatch.setenv("AUDIO_BUCKET", "sth-test-audio")


def test_job_name_format_and_uniqueness():
    first = transcribe.job_name("papa", "2026-12-19", 42)
    second = transcribe.job_name("papa", "2026-12-19", 43)
    assert first == "sth-papa-2026-12-19-42"
    assert first != second
    assert transcribe.job_name("papa", "2026-12-19", "42").endswith("-42")


def test_job_name_is_sanitised_and_short_enough():
    name = transcribe.job_name("papa/../x", "2026-12-19", "msg with spaces!")
    assert len(name) <= 200
    assert all(character.isalnum() or character in "._-" for character in name)
    long_name = transcribe.job_name("p" * 150, "2026-12-19", "m" * 150)
    assert len(long_name) <= 200
    assert long_name.startswith("sth-")


def test_transcribe_uploads_polls_returns_text_and_cleans_up(monkeypatch):
    _patched_env(monkeypatch)
    job = "sth-papa-2026-12-19-42"
    s3 = FakeS3(transcript_key=f"transcripts/{job}.json")
    tx = FakeTranscribe(["IN_PROGRESS", "COMPLETED"])
    sleeps = []

    result = transcribe.transcribe_and_cleanup(
        b"OGGDATA",
        "papa",
        "2026-12-19",
        42,
        s3_client=s3,
        transcribe_client=tx,
        sleep=sleeps.append,
        timeout=10,
        poll_interval=1.5,
    )

    assert result == "seene mein dard hai"
    assert s3.puts[0]["Key"] == f"audio/papa/2026-12-19/{job}.ogg"
    assert s3.puts[0]["Body"] == b"OGGDATA"
    assert s3.puts[0]["Bucket"] == "sth-test-audio"
    assert tx.starts[0]["TranscriptionJobName"] == job
    assert tx.starts[0]["MediaFormat"] == "ogg"
    assert tx.starts[0]["OutputBucketName"] == "sth-test-audio"
    assert tx.starts[0]["OutputKey"] == f"transcripts/{job}.json"
    assert sleeps == [1.5]
    # audio + transcript JSON + Transcribe job are all deleted
    assert set(s3.deleted) == {
        f"audio/papa/2026-12-19/{job}.ogg",
        f"transcripts/{job}.json",
    }
    assert tx.deleted_jobs == [job]


def test_empty_transcript_returns_empty_string_and_cleans_up(monkeypatch):
    _patched_env(monkeypatch)
    job = "sth-papa-2026-12-19-50"
    s3 = FakeS3(transcript_key=f"transcripts/{job}.json", transcript_text="   ")
    tx = FakeTranscribe(["COMPLETED"])
    result = transcribe.transcribe_and_cleanup(
        b"OGG", "papa", "2026-12-19", 50, s3_client=s3, transcribe_client=tx, timeout=1
    )
    assert result == ""
    assert len(s3.deleted) == 2
    assert tx.deleted_jobs == [job]


def test_failed_job_raises_and_still_deletes_audio(monkeypatch):
    _patched_env(monkeypatch)
    job = "sth-papa-2026-12-19-51"
    s3 = FakeS3(transcript_key=f"transcripts/{job}.json")
    tx = FakeTranscribe(["FAILED"])
    with pytest.raises(RuntimeError, match="transcription failed"):
        transcribe.transcribe_and_cleanup(
            b"OGG", "papa", "2026-12-19", 51, s3_client=s3, transcribe_client=tx, timeout=1
        )
    assert f"audio/papa/2026-12-19/{job}.ogg" in s3.deleted
    assert tx.deleted_jobs == [job]


def test_timeout_raises_and_still_deletes_audio(monkeypatch):
    _patched_env(monkeypatch)
    job = "sth-papa-2026-12-19-52"
    s3 = FakeS3(transcript_key=f"transcripts/{job}.json")
    tx = FakeTranscribe(["IN_PROGRESS", "IN_PROGRESS", "IN_PROGRESS"])
    with pytest.raises(TimeoutError):
        transcribe.transcribe_and_cleanup(
            b"OGG",
            "papa",
            "2026-12-19",
            52,
            s3_client=s3,
            transcribe_client=tx,
            sleep=lambda _: None,
            timeout=0,
            poll_interval=0,
        )
    assert f"audio/papa/2026-12-19/{job}.ogg" in s3.deleted
    assert tx.deleted_jobs == [job]


def test_conflict_on_redelivered_message_replaces_job(monkeypatch):
    _patched_env(monkeypatch)
    job = "sth-papa-2026-12-19-53"
    s3 = FakeS3(transcript_key=f"transcripts/{job}.json")
    tx = FakeTranscribe(["COMPLETED"], start_errors=[ConflictError()])

    result = transcribe.transcribe_and_cleanup(
        b"OGG", "papa", "2026-12-19", 53, s3_client=s3, transcribe_client=tx, timeout=1
    )

    assert result == "seene mein dard hai"
    assert len(tx.starts) == 2
    assert tx.deleted_jobs.count(job) >= 2  # stale delete + final cleanup
    assert f"audio/papa/2026-12-19/{job}.ogg" in s3.deleted


def test_missing_bucket_raises_before_upload(monkeypatch):
    monkeypatch.delenv("AUDIO_BUCKET", raising=False)
    s3 = FakeS3()
    tx = FakeTranscribe(["COMPLETED"])
    with pytest.raises(RuntimeError, match="AUDIO_BUCKET"):
        transcribe.transcribe_and_cleanup(
            b"OGG", "papa", "2026-12-19", 54, s3_client=s3, transcribe_client=tx
        )
    assert s3.puts == []
