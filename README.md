# wings-sqlite 0.0.1

A Wings actor for the system SQLite library. The binding declarations, parameter handling, transactions and result conversion live in `src/lib.wings`. Use a Wings toolchain with `native_async`, a host C compiler and the SQLite development headers and library. The system library must also be available on the deployment host.

## Run the example

```sh
wings run examples/notes -- --native db=:memory:
```

Send one JSON line at a time. Poll `status` until it stops returning `pending` before starting the next operation.

```jsonl
{"message":"save","args":["hello"]}
{"message":"status","args":[]}
{"message":"list","args":[]}
{"message":"status","args":[]}
```

Use `--native db=/absolute/path/notes.db` to persist data. Each `Database` actor has its own connection in a separate process. An in-memory database is lost when that session closes. This package is intended for trusted applications and trusted SQL; bind untrusted values as parameters.

## API

Import `Database`, `query`, `execute`, `transaction`, `statement` and `cell` using your dependency alias. See `examples/notes/wings.json` for a path dependency and `examples/notes/main.wings` for request handling.

- `submit(request)` returns a positive ticket, or zero for a busy actor or invalid request. `poll(ticket)` retains only the latest ticket and returns `pending`, a JSON string, `failed`, `timeout`, `cancelled` or `unknown`.
- `query(sql, params)` accepts read-only SELECT or WITH queries, returning `{"rows":[[...]]}`. Pass the parsed document to `cell(doc, row, column)` with zero-based indices.
- `execute(sql, params)` runs one non-returning write. `transaction([statement(...), ...])` groups 1 to 32 writes under `BEGIN IMMEDIATE`. A failed step rolls the group back. Success returns `{"changes":1}` with the connection’s change-count delta. Supported leading keywords: CREATE, DROP, ALTER, INSERT, UPDATE, DELETE and REPLACE.
- Use a JSON array of positional parameters. Supported values: null, booleans as 0/1, signed integers, finite floats and NUL-free text. Blob results are unsupported. Use one statement per step, without leading comments. Limits: 32 KiB request, 128 parameters per statement, 64 columns, 256 rows, 8192 bytes per cell and a 48000-byte result budget.
- `cancel(ticket)` targets the active native call. Each call has a five-second deadline, not a deadline for the whole batch. Cancellation or transport failure may close the session. Reopen on the next request; verify the outcome before retrying a write because a completed commit cannot be undone.

## Verification

With `wings`, `wings-vm` and the matching runtime archive installed, run `python3 verify.py` or set `WINGS` to the compiler path. Python is used only by the verification script. It builds both deployment formats and checks grants, Unicode binding, scalar values, rollback, cancellation, file persistence and in-memory operation.
