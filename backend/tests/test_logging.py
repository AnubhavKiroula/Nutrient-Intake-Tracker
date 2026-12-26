import json
import logging
import sys
from collections.abc import Iterator

import pytest

from app.core.logging import JsonFormatter, RequestIdFilter, configure_logging, request_id_var


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    """configure_logging() replaces the root handlers; put pytest's back afterwards."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def make_record(**extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    record.__dict__.update(extra)
    return record


def test_json_formatter_emits_one_object_with_extra_fields() -> None:
    line = JsonFormatter().format(make_record(request_id="abc", status_code=200))

    payload = json.loads(line)
    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert payload["message"] == "hello world"
    assert payload["request_id"] == "abc"
    assert payload["status_code"] == 200
    assert payload["timestamp"].endswith("+00:00")
    assert "\n" not in line


def test_json_formatter_drops_uvicorn_colour_codes() -> None:
    line = JsonFormatter().format(make_record(color_message="\x1b[1mhello\x1b[0m"))

    assert "color_message" not in json.loads(line)


def test_json_formatter_includes_the_traceback() -> None:
    try:
        raise ValueError("bad value")
    except ValueError:
        record = make_record()
        record.exc_info = sys.exc_info()

    payload = json.loads(JsonFormatter().format(record))

    assert "ValueError: bad value" in payload["exception"]


def test_request_id_filter_uses_a_dash_outside_a_request() -> None:
    record = make_record()

    assert RequestIdFilter().filter(record) is True
    assert record.__dict__["request_id"] == "-"


def test_request_id_filter_uses_the_current_request_id() -> None:
    record = make_record()
    token = request_id_var.set("req-1")
    try:
        RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)

    assert record.__dict__["request_id"] == "req-1"


def test_production_logging_writes_json_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)

    logging.getLogger("app.test").info("started", extra={"port": 8000})

    payload = json.loads(capsys.readouterr().out)
    assert payload["message"] == "started"
    assert payload["port"] == 8000
    assert payload["request_id"] == "-"


def test_development_logging_writes_readable_text(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=False)

    logging.getLogger("app.test").info("started")

    assert "INFO     [-] app.test: started" in capsys.readouterr().out


def test_log_level_is_applied(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING", json_logs=False)

    logging.getLogger("app.test").info("too quiet to show")

    assert capsys.readouterr().out == ""
