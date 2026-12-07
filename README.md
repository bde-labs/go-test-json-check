# go-test-json-check

Check one saved Go test JSON stream for test2json event rules.

![Checks](https://github.com/bde-labs/go-test-json-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run directly from a Git checkout with uvx:

```sh
uvx --from git+https://github.com/bde-labs/go-test-json-check go-test-json-check samples/clean.json
```

Or install with pipx:

```sh
pipx install git+https://github.com/bde-labs/go-test-json-check
```

From a checkout, run without installing:

```sh
python3 -B -m go_test_json_check samples/clean.json
# ok
```

## What it checks

The checker validates UTF-8, one JSON event per line, event fields and types, timestamps, action-specific fields, and the first event. It reports the first error.

## Scope and non-goals

The tool reads one saved stream. It does not run tests, access the network, or write files. It does not check event ordering beyond the first event.

## Contributing

Run `bash check` from the project directory before submitting changes. The checks use only Python's standard library.
