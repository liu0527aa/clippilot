from app.core.events import JobEvent, JobEventType, format_sse_event


def test_format_sse_event_includes_payload() -> None:
    event = JobEvent(job_id='job-1', type=JobEventType.stage_started, stage='transcribe', message='start', data={'step': 1})
    payload = format_sse_event(event)
    assert f'id: {event.id}' in payload
    assert 'event: stage_started' in payload
    assert '"step":1' in payload.replace(' ', '')
