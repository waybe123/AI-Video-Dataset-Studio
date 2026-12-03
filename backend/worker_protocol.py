import json

from backend.dataset_worker import EVENT_PREFIX


ALLOWED_EVENTS = frozenset({
    "started",
    "progress",
    "result",
    "error"
})


def parse_worker_event(line):
    if not isinstance(line, str):
        raise ValueError("Invalid worker output")

    line = line.strip()

    if not line.startswith(EVENT_PREFIX):
        return None

    try:
        event = json.loads(line[len(EVENT_PREFIX):])
    except json.JSONDecodeError as error:
        raise ValueError("Malformed worker event") from error

    if not isinstance(event, dict):
        raise ValueError("Invalid worker event structure")

    event_type = event.get("type")
    payload = event.get("payload")

    if not isinstance(event_type, str):
        raise ValueError("Invalid worker event type")

    if event_type not in ALLOWED_EVENTS:
        raise ValueError("Unknown worker event type")

    if not isinstance(payload, dict):
        raise ValueError("Invalid worker event payload")

    return {
        "type": event_type,
        "payload": payload
    }
