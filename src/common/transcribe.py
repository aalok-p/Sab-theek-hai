"""S3 audio -> Transcribe -> transcript, with cleanup (Person A).

Rules from the plan:
* one unique job name per voice note: ``sth-<parent>-<date>-<message_id>``
* the audio object is deleted in a ``finally`` block, even on failure
* the transcript output JSON and the Transcribe job are deleted too; the raw
  transcript is returned in memory only and is never logged or stored here.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time

logger = logging.getLogger(__name__)

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe(value: object) -> str:
    cleaned = _SAFE.sub("-", str(value)).strip("-")
    return cleaned or "x"


def job_name(parent_id: str, date: str, message_id: object) -> str:
    """``sth-<parent>-<date>-<message_id>``; sanitized and <= 200 characters."""
    raw = f"sth-{_safe(parent_id)}-{_safe(date)}-{_safe(message_id)}"
    if len(raw) <= 190:
        return raw
    digest = hashlib.sha1(raw.encode()).hexdigest()[:10]
    return f"{raw[:178]}-{digest}"


def transcribe_and_cleanup(
    audio: bytes,
    parent_id: str,
    date: str,
    message_id: object,
    media_format: str = "ogg",
    *,
    s3_client=None,
    transcribe_client=None,
    sleep=time.sleep,
    timeout: float | None = None,
    poll_interval: float | None = None,
) -> str:
    """Upload, transcribe, clean up and return the transcript (may be empty)."""
    import boto3

    region = os.environ.get("AWS_REGION")
    s3 = s3_client or boto3.client("s3", region_name=region)
    transcribe = transcribe_client or boto3.client("transcribe", region_name=region)

    bucket = os.environ.get("AUDIO_BUCKET")
    if not bucket:
        raise RuntimeError("AUDIO_BUCKET is not set")

    job = job_name(parent_id, date, message_id)
    audio_key = f"audio/{_safe(parent_id)}/{_safe(date)}/{job}.{_safe(media_format)}"
    transcript_key = f"transcripts/{job}.json"
    if timeout is None:
        timeout = float(os.environ.get("TRANSCRIBE_TIMEOUT", "120"))
    if poll_interval is None:
        poll_interval = float(os.environ.get("TRANSCRIBE_POLL_SECONDS", "2"))

    s3.put_object(
        Bucket=bucket,
        Key=audio_key,
        Body=audio,
        ContentType="audio/ogg" if media_format in ("ogg", "oga", "opus") else "audio/mpeg",
    )

    try:
        kwargs = {
            "TranscriptionJobName": job,
            "Media": {"MediaFileUri": f"s3://{bucket}/{audio_key}"},
            "MediaFormat": "ogg" if media_format in ("ogg", "oga", "opus") else media_format,
            "LanguageCode": os.environ.get("TRANSCRIBE_LANGUAGE", "hi-IN"),
            "OutputBucketName": bucket,
            "OutputKey": transcript_key,
        }
        try:
            transcribe.start_transcription_job(**kwargs)
        except Exception as exc:  # a redelivered SQS message can reuse the job name
            code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            if code != "ConflictException":
                raise
            logger.info("transcribe job %s already existed; replacing it", job)
            try:
                transcribe.delete_transcription_job(TranscriptionJobName=job)
            except Exception:
                logger.exception("could not delete stale transcribe job %s", job)
            transcribe.start_transcription_job(**kwargs)

        deadline = time.monotonic() + timeout
        while True:
            result = transcribe.get_transcription_job(TranscriptionJobName=job)
            job_detail = result.get("TranscriptionJob", result)
            status = job_detail.get("TranscriptionJobStatus")
            if status == "COMPLETED":
                break
            if status == "FAILED":
                reason = job_detail.get("FailureReason", "unknown")
                raise RuntimeError(f"transcription failed for {job}: {reason}")
            if time.monotonic() >= deadline:
                raise TimeoutError(f"transcription timed out for {job}")
            if poll_interval > 0:
                sleep(poll_interval)

        obj = s3.get_object(Bucket=bucket, Key=transcript_key)
        body = obj["Body"]
        raw = body.read() if hasattr(body, "read") else body
        payload = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        transcripts = (payload.get("results") or {}).get("transcripts") or []
        text = (transcripts[0].get("transcript") if transcripts else "") or ""
        return " ".join(str(text).split()).strip()
    finally:
        for key in (audio_key, transcript_key):
            try:
                s3.delete_object(Bucket=bucket, Key=key)
            except Exception:
                logger.exception("could not delete s3://%s/%s", bucket, key)
        try:
            transcribe.delete_transcription_job(TranscriptionJobName=job)
        except Exception:
            logger.exception("could not delete transcribe job %s", job)
