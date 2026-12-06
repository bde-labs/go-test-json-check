"""Validate a saved Go test JSON stream."""

import datetime
import json
import math
import re
import sys
from pathlib import Path

KEYS = {"Action", "Time", "Package", "Test", "Elapsed", "Output", "OutputType", "FailedBuild", "Key", "Value", "Path"}
ACTIONS = {"start", "run", "pause", "cont", "pass", "bench", "fail", "output", "skip", "attr", "artifacts"}
OUTPUT_TYPES = {"frame", "error", "error-continue"}
TIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]{1,9}))?(Z|[+-]([0-9]{2}):([0-9]{2}))\Z"
)
STRING_FIELDS = (("Package", "package"), ("Test", "test"), ("Output", "output"),
                 ("OutputType", "output-type"), ("FailedBuild", "failed-build"),
                 ("Key", "key"), ("Value", "value"), ("Path", "path"))


def valid_time(value):
    match = TIME.fullmatch(value)
    if not match:
        return False
    year, month, day, hour, minute, second, _fraction, _zone, offset_hour, offset_minute = match.groups()
    if offset_hour is not None and (int(offset_hour) > 23 or int(offset_minute) > 59):
        return False
    try:
        datetime.datetime(int(year), int(month), int(day), int(hour), int(minute), int(second))
    except ValueError:
        return False
    return True


def line_error(line, number):
    if not line.strip():
        return "blank-line"
    duplicates = []

    def pairs_hook(pairs):
        obj = {}
        repeated = None
        for key, value in pairs:
            if key in obj and repeated is None:
                repeated = key
            obj[key] = value
        if repeated is not None:
            duplicates.append(repeated)
        return obj

    def reject_constant(value):
        raise ValueError(value)

    try:
        event = json.loads(line, object_pairs_hook=pairs_hook, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        return "not-json"
    if duplicates:
        return "duplicate-key: " + json.dumps(duplicates[0], ensure_ascii=True)
    if not isinstance(event, dict):
        return "not-object"
    for key in event:
        if key not in KEYS:
            return "unknown-key: " + json.dumps(key, ensure_ascii=True)
    if "Action" not in event:
        return "missing-action"
    action = event["Action"]
    if not isinstance(action, str):
        return "action-not-string"
    if action not in ACTIONS:
        return "action-unknown"
    if "Time" in event:
        if not isinstance(event["Time"], str):
            return "time-not-string"
        if not valid_time(event["Time"]):
            return "bad-time"
    for key, code in STRING_FIELDS:
        if key == "Output" and "Elapsed" in event:
            elapsed = event["Elapsed"]
            if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
                return "elapsed-not-number"
            if isinstance(elapsed, float) and not math.isfinite(elapsed):
                return "elapsed-not-finite"
        if key in event and not isinstance(event[key], str):
            return code + "-not-string"
    if "Output" in event and action != "output":
        return "output-not-allowed"
    if action == "output" and "Output" not in event:
        return "output-required"
    if "OutputType" in event and action != "output":
        return "output-type-not-allowed"
    if "OutputType" in event and event["OutputType"] not in OUTPUT_TYPES:
        return "output-type-unknown"
    if "FailedBuild" in event and action != "fail":
        return "failed-build-not-allowed"
    if "Key" in event and action != "attr":
        return "key-not-allowed"
    if "Value" in event and action != "attr":
        return "value-not-allowed"
    if "Path" in event and action != "artifacts":
        return "path-not-allowed"
    if action == "pause" and event.get("Test", "").startswith("Benchmark"):
        return "benchmark-pause"
    if number == 1 and action != "start":
        return "first-not-start"
    return None


def split_lines(contents):
    if not contents:
        return []
    normalized = contents.replace("\r\n", "\n").replace("\r", "\n")
    if normalized.endswith("\n"):
        normalized = normalized[:-1]
    return normalized.split("\n")


def run(argv, read_path):
    if not isinstance(argv, list) or len(argv) != 2 or not isinstance(argv[1], str):
        return 2, "", "usage: go-test-json-check <path>\n"
    try:
        data = read_path(argv[1])
    except FileNotFoundError:
        return 2, "", "not-found\n"
    except IsADirectoryError:
        return 2, "", "not-file\n"
    except (OSError, ValueError):
        return 2, "", "not-readable\n"
    if not isinstance(data, bytes):
        return 2, "", "not-readable\n"
    if not data:
        return 1, "fail: empty-file\n", ""
    try:
        contents = data.decode("utf-8")
    except UnicodeDecodeError:
        return 1, "fail: not-utf8\n", ""
    for number, line in enumerate(split_lines(contents), 1):
        error = line_error(line, number)
        if error:
            return 1, "fail: line {}: {}\n".format(number, error), ""
    return 0, "ok\n", ""


def main():
    code, stdout, stderr = run(sys.argv, lambda path: Path(path).read_bytes())
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    raise SystemExit(code)
