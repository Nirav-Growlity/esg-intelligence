# files

Object storage and uploads (M9, `docs/spec/files.md`, `docs/spec/_platform/files-and-storage.md`; ADR 0003 B6, ADR 0005 D9). Cloudflare R2 in production, RustFS locally, both through the S3 API. Other apps read and write objects only through `storage.store()`.

## Owns

- `storage.py`: the `Storage` interface and its two adapters. `S3Storage` (boto3, path style, signed links from the public endpoint) and `MemoryStorage` (tests, through `use(...)`; `tests/conftest.py` puts a fresh one in place for every test). `store()` is the configured adapter.
- `models.py`: `Upload` (org-scoped, RLS), one row per presigned upload a person started: key, file name, declared size and type, `claimed_at` once a write took it.
- `uploads.py`: limits from a form field's `file` config, `start` (the row and a signed PUT valid 300 s) and `claim` (the checks before a write keeps the object).
- `tasks.py`: `files.discard_stale_uploads`, daily at 00:30, removes unclaimed uploads older than a day, the object first, then the row.

## Operations

None of its own. `ghg.start_upload` starts an entry's upload; `ghg.create_entry` and `ghg.update_entry` claim it. `documents.start_upload` and `documents.read` do the same for a bill to be read, and `documents.discard_old` deletes the ones no entry kept.

## Invariants

- The browser never sends file bytes to the API. It PUTs to the signed link; the write that keeps the file names the upload's id.
- A claim refuses unless the same person started the upload, it is unclaimed and under a day old, its key sits in the entry's own folder, and the stored object matches the declared size, type and first bytes (`SIGNATURES`). The checks run on the server even though the browser checks first.
- Storage reads may run inside an operation's execute; writes and deletes run only after commit (`transaction.on_commit`), so a rolled-back write leaves storage as it was.
- Download links are signed for a short time and name the file in their `Content-Disposition`; nothing serves an object by a key the caller supplies.
- With `DEBUG` on, the adapter creates the bucket and sets the CORS rule a browser upload needs (origin `APP_URL`, method PUT, headers `content-type` and `if-none-match`). R2's bucket and its CORS rule are made by the operator: allow PUT from the app's origin with the headers `content-type` and `if-none-match`. Before going live, check on R2 that a signed link refuses a second PUT (412) and a body of another length (403), as `tests/test_files_storage.py` checks on RustFS.

## Tests

- `tests/test_files_storage.py`: both adapters against one contract; the S3 case and the browser preflight run against the local RustFS and skip when port 9000 does not answer.
- `tests/test_entry_files.py`: starting, claiming, replacing, clearing and downloading entry files through the HTTP routes, and the daily cleanup.
