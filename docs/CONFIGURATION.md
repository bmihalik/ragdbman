# Configuration

ragdbman reads its application configuration from TOML. The default path is
`~/.config/ragdbman/config.toml`; every command also accepts `--config PATH`.
Run the following command to create a file containing every current TOML setting
and its default value:

```sh
uv run ragdbman init
```

`init` creates parent directories as needed and refuses to overwrite an existing
file. It also adds commented examples for optional converter programs. Paths in
configuration accept `~` expansion where they are used.

All sections and setting names are strict. Unknown sections, unknown settings,
wrong value types, out-of-range values, and invalid relationships between
settings fail with `CONFIG_INVALID`. Missing sections and settings use the
built-in defaults. The daemon reads configuration at startup; restart it after
editing the file. Direct CLI commands load the file for each invocation.

Many defaults become permanent collection properties when a collection is
created. In particular, the selected embedding model and chunk size/overlap are
stored with the collection and are not changed by later edits to the global
configuration. Create a new collection and reindex when those properties must
change.

## Environment variables

Secrets and a few process-wide overrides deliberately stay outside TOML.

| Variable | Default | Meaning |
|---|---:|---|
| `RAGDBMAN_AUTH_TOKEN` | unset | Administrator secret for REST, the web UI, and administrative MCP. It is required by `password` and `oauth_proxy` modes, whenever `RAGDBMAN_QUERY_TOKEN` is set, and whenever administrative MCP is enabled. |
| `RAGDBMAN_QUERY_TOKEN` | unset | Separate Bearer token for the read-only MCP query profile. It must differ from the administrator token. The administrator token is also accepted by the query profile. |
| `RAGDBMAN_LOG` | TOML `logging.level` | Process log-level override. Command-line `--log-level` has higher priority. |
| `RAGDBMAN_KC_DEFAULT_TOP_K` | `3` | Internal Knowledge Card retrieval default. Integer at least 1; public `corpus_query` instead defaults to `limit=5`. |
| `RAGDBMAN_KC_MIN_SIMILARITY` | `0.65` | Default Knowledge Card relevance cutoff, from 0 through 1. A request's `minimum_score` overrides it. |
| `RAGDBMAN_KC_ALPHA_NEGATIVE` | `0.30` | Weight subtracted for negative-applicability similarity in expert Knowledge Card scoring, from 0 through 1. |
| `RAGDBMAN_KC_BETA_DESCRIPTION` | `0.20` | Description-similarity weight added in expert Knowledge Card scoring, from 0 through 1. |

Knowledge Card variables are read and validated when the engine starts. Invalid
integers, non-finite numbers, or values outside their accepted ranges prevent
startup. See [Knowledge Cards](KNOWLEDGE_CARDS.md) for the complete scoring rules.

The log-level precedence is:

1. `--log-level` on the command line.
2. `RAGDBMAN_LOG` in the process environment.
3. `logging.level` in TOML.

Do not put authentication tokens in TOML, command URLs, or version control.
Credentials are captured when the web application is created, so changing them
also requires a daemon restart.

## Server and security

### Server settings

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `server.bind` | `"127.0.0.1"` | Address passed to Uvicorn. Loopback is the safe default. A non-loopback IP or hostname requires `allow_remote_bind=true`; `localhost` and loopback IP addresses are recognized as local. |
| `server.port` | `8765` | TCP port shared by the web UI, REST API, and MCP endpoints. Accepted range: 1–65535. |
| `server.mcp_path` | `"/mcp"` | Base URL path for MCP. The query and optional admin endpoints become `<mcp_path>/query` and `<mcp_path>/admin`. It must be an absolute, non-root path without a trailing slash, empty/`.`/`..` segments, `?`, `#`, `%`, or `\`, and must not collide with reserved application routes. |
| `server.mcp_admin_enabled` | `false` | Creates the administrative MCP profile. It exposes collection and indexing operations in addition to query tools, requires `RAGDBMAN_AUTH_TOKEN`, and is disabled entirely when false. |
| `server.mcp_default_collections` | `[]` | Collection names used when an MCP/corpus query omits `collections`. An empty list forces callers to select at least one collection. Duplicates are removed while preserving order. |
| `server.mcp_allowed_collections` | omitted | Query-profile allowlist. Omitted means explicitly requested access to any collection; `[]` permits none; a nonempty list permits only those names. Every default collection must also be in this list. The admin profile is not restricted by this allowlist. |
| `server.web_auth_mode` | `"local"` | Authentication policy: `local`, `password`, or `oauth_proxy`; details follow below. |
| `server.allow_remote_bind` | `false` | Explicit acknowledgement that the daemon may listen beyond loopback. Enabling it while `web_auth_mode="local"` is invalid; remote access must use authenticated mode. This flag does not provide TLS. |
| `server.shutdown_grace_seconds` | `5` | Positive finite Uvicorn request-drain period after shutdown starts. New mutations are rejected and active work is asked to stop before this drain completes. |
| `server.shutdown_timeout_seconds` | `30` | Positive finite overall deadline for graceful CLI/daemon shutdown. It must be greater than `shutdown_grace_seconds`. Expiry, or a second signal, forces owned converter groups to stop and exits without guaranteeing all cleanup. |

`mcp_default_collections` is a request default, not an access-control boundary.
Use `mcp_allowed_collections` to constrain the query profile. `corpus_describe`
without an explicit collection lists the permitted catalog; an explicit request
outside the allowlist fails rather than being silently filtered.

### Authentication modes

| Mode | Behavior |
|---|---|
| `local` | Only local hostnames/loopback access is accepted. With no configured token and no admin MCP, the browser and REST API need no credentials. Setting either token or enabling admin MCP protects web/REST routes too. |
| `password` | Requires `RAGDBMAN_AUTH_TOKEN`. Browsers use HTTP Basic with the token as the password; the username is ignored. REST and admin MCP may use `Authorization: Bearer <admin-token>`. |
| `oauth_proxy` | Requires `RAGDBMAN_AUTH_TOKEN`. An authenticated reverse proxy must remove any client-supplied `Authorization` header and inject `Authorization: Bearer <admin-token>` after authenticating the user. ragdbman is not an OAuth provider and does not validate arbitrary third-party JWTs. |

MCP always requires Bearer authentication, including on loopback. The query
profile accepts the distinct query token or the admin token; the admin profile
accepts only the admin token. A query token never authorizes the web UI, REST
administration, or admin MCP.

Use TLS at a reverse proxy, firewall the backend listener, and do not expose
`local` mode publicly. The application also rejects unacceptable Host headers,
cross-origin browser requests, and remote requests not enabled by configuration,
but these checks do not replace TLS or a network firewall.

### Security settings

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `security.allow_file_uri_links` | `true` | When a result requests links, include a `file://` URI for an absolute indexed source path. Setting false suppresses the URI only; `source_path` and indexing behavior are unchanged. |
| `security.allow_http_source_urls` | `true` | When a result requests links, include a source's persisted original HTTP/HTTPS URL. Setting false suppresses that output field; it does not delete stored provenance. |
| `security.allow_arbitrary_paths_from_mcp` | `false` | When false, path-taking operations accept only paths under `storage.allowed_source_roots` or a collection's managed-upload root. When true, that allowlist check is bypassed across interfaces despite the historical setting name. This greatly expands filesystem access and is strongly discouraged, especially for a network service. |

## Storage

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `storage.data_dir` | `"~/.local/share/ragdbman"` | Main application-data directory. It contains collection databases, graph databases, managed uploads, and cached tokenizer files. The process creates it if necessary and takes an ownership lock to prevent concurrent direct access. |
| `storage.registry_path` | `"~/.config/ragdbman/collections.json"` | JSON registry that maps collection names to their stored metadata. It is maintained by ragdbman and can be reconstructed from collection databases by registry repair. Do not edit it as application configuration. |
| `storage.temp_dir` | `"~/.local/share/ragdbman/tmp"` | Reserved schema field. It currently does not choose converter workspaces; use `media.scratch_dir` for those. |
| `storage.allowed_source_roots` | `[]` | Filesystem directory allowlist for external sources. Each supplied source path is expanded, resolved, and must be within one of these roots unless it is inside that collection's managed-upload root. With the default empty list, external roots/files are rejected. |
| `storage.audit_log_retention_days` | `365` | Keep audit rows newer than this many days. Must be at least 1. Expired rows are deleted during engine startup/recovery for each collection. |
| `storage.markdown_sidecar_enabled` | `true` | For general document collections, write normalized Markdown beside each source under the configured sidecar directory and index that normalized representation. False extracts directly without creating sidecar files. Source-code collections always disable sidecars. |
| `storage.markdown_sidecar_dir_name` | `".ragdbman"` | Name of the sidecar directory created inside each source directory. It must be one directory name, not empty, `.`, `..`, or a path containing `/` or `\`. Scanner discovery always excludes a directory with this name to avoid re-indexing generated artifacts. |

Sidecar directories must not be symbolic links. For Markdown/text inputs,
ragdbman uses a link or copy where appropriate; for converted formats it writes
normalized Markdown and may place extracted images under a sidecar image
directory. Disabling database-derived text with `defaults.store_derived_text`
does not disable filesystem sidecars; these are separate features.

`data_dir` and databases are not temporary. Back them up together with original
sources. `temp_dir` and converter scratch directories are not substitutes for a
backup and are not included as user data in collection exports.

## Embeddings

All settings in this section are under `[ollama]`.

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `ollama.base_url` | `"http://127.0.0.1:11434"` | Base URL of the Ollama-compatible service. ragdbman posts to `/api/embed`; a trailing slash is removed. |
| `ollama.embedding_model` | `"bge-m3:567m"` | Default model for newly created general and Knowledge Card collections, tokenizer fetching when `--model` is omitted, and health probes. Existing collections retain their stored model. |
| `ollama.source_code_embedding_model` | `"unclemusclez/jina-embeddings-v2-base-code:f16"` | Default embedding model for newly created `source_code` collections. Existing collections retain their stored model. |
| `ollama.keep_alive` | `"24h"` | String sent as Ollama's `keep_alive` value on embedding requests. It controls model residency according to the connected Ollama server's accepted syntax. |
| `ollama.request_timeout_seconds` | `300` | Positive HTTP timeout used by the Ollama client. A transport timeout becomes `OLLAMA_UNAVAILABLE`. The health endpoint additionally wraps its probe in a fixed 3-second wait. |
| `ollama.embedding_batch_size` | `32` | Maximum number of texts placed in one `/api/embed` request. Must be at least 1. A single embedding call sends its batches sequentially. Lower this if the model/server cannot handle the memory or context demand of larger batches. |
| `ollama.max_concurrent_embedding_requests` | `4` | Process-wide semaphore limit for simultaneously active embedding HTTP requests in one engine. Accepted range: 1–32. It is independent of file-pipeline concurrency. |
| `ollama.health_check_seconds` | `30` | Reserved integer, at least 1. The current implementation probes Ollama when health status is requested rather than running a periodic background loop, so changing this value has no current scheduling effect. |
| `ollama.bge_m3_options` | `{}` | Arbitrary TOML table forwarded as Ollama `options` only when the selected model name starts with `bge-m3`. It is ignored for other model names. Values must be real options understood by the Ollama server. |

Every embedding request also sends `truncate=false`; oversized input therefore
fails instead of being silently shortened. ragdbman verifies response count,
nonempty finite numeric vectors, and dimensions. It never substitutes fake or
zero embeddings.

Example BGE-M3 runtime options:

```toml
[ollama.bge_m3_options]
num_thread = 8
num_ctx = 8192
```

Changing an embedding model for an existing collection is intentionally not a
live configuration operation: stored vectors and query vectors must have the
same model and dimension. Create/rebuild a suitable collection instead of
editing registry/database metadata.

## Scan and chunk defaults

### General defaults

All settings in this table are under `[defaults]`.

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `defaults.chunk_size_tokens` | `256` | Target maximum token budget for chunks in newly created general collections. Must be at least 1 and greater than `chunk_overlap_tokens`. Structural/atomic blocks and indivisible source lines can exceed the target. |
| `defaults.chunk_overlap_tokens` | `64` | Target repeated context between adjacent chunks in newly created general collections. Must be nonnegative and strictly smaller than `chunk_size_tokens`. |
| `defaults.scan_batch_size` | `100` | Number of completed files between INFO-level scan progress reports. Must be at least 1. It does not control SQL transaction size, embedding batch size, or concurrency. |
| `defaults.max_concurrent_files` | `4` | Maximum file indexing pipelines in flight for one scan job. Accepted range: 1–32. A collection still has one mutation owner, and embedding requests are separately limited by Ollama concurrency. |
| `defaults.max_file_size_mb` | `500` | Maximum decoded upload/source-file size in MiB. Must be at least 1. It also determines HTTP upload/body bounds with protocol overhead. Graph parsing has a separate, usually smaller limit. |
| `defaults.recursive_scan` | `true` | Reserved global field. Current scan requests and registered roots have their own `recursive` value, which defaults to true; changing this field does not change those defaults. Use `--no-recursive` or the request/root option. |
| `defaults.follow_symlinks` | `false` | Controls discovery of symbolic-link files and directories. False skips both. True follows them while tracking resolved directories to avoid simple directory cycles. Path authorization still evaluates resolved paths. |
| `defaults.store_derived_text` | `true` | Store each extracted document's full derived text and extractor metadata in the collection's `artifacts` table. False still stores searchable chunks and embeddings, but omits that full-text artifact. |
| `defaults.preserve_artifacts` | `true` | Reserved compatibility field. It currently does not preserve converter scratch directories; normal and cancelled converter calls clean their temporary workspaces. Emergency forced exit can leave scratch data. |
| `defaults.index_hidden_files` | `false` | Include files and directories whose basename starts with `.` during directory discovery. The configured sidecar directory is excluded regardless of this value. Explicit path operations remain subject to their normal validation. |
| `defaults.allow_approximate_tokenizer` | `false` | Permit the fallback estimate of one token per four Unicode characters when the exact cached `tokenizer.json` for a collection model is absent. False fails with `CONFIG_INVALID` and asks you to run `ragdbman fetch-tokenizer`. |
| `defaults.locale` | `"en"` | Locale hint for deterministic numeric metadata extraction, not the UI language. Values beginning with `de` or `hu` use comma-decimal/dot-thousands parsing; other values use the default number format. It does not set transcription language. |

Chunk defaults are copied into a collection when it is created. Request fields
`chunk_size_tokens`, `chunk_overlap_tokens`, or an explicit collection embedding
model override the corresponding creation defaults. Knowledge Cards embed whole
fields and reject chunk-size overrides.

The exact tokenizer is resolved from
`<storage.data_dir>/tokenizer/<collection-model>.json`, using a filesystem-safe
encoding of the model name. Token boundaries and budgets are based on the
collection's actual model, not merely the current global model default.
Approximate mode is an explicit availability tradeoff: chunk sizes become
estimates and may not match model tokenization.

### Source-code defaults

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `source_code.chunk_size_tokens` | `400` | Target token budget copied into newly created source-code collections. Must be at least 1 and greater than the source-code overlap. AST boundaries are preferred when graph parsing succeeds; physical source lines are never split. |
| `source_code.chunk_overlap_tokens` | `60` | Target overlap copied into newly created source-code collections. Must be nonnegative and strictly smaller than the source-code chunk size. |

Source-code collections use `ollama.source_code_embedding_model` and these two
chunk defaults, but still use `[defaults]` for file-size limits, concurrency,
scanner behavior, tokenizer policy, derived-text storage, and locale.

## Search

All settings in this section are under `[search]`.

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `search.default_top_k` | `8` | Result count used by direct per-collection search and internal retrieval helpers when they omit `top_k`. Must be at least 1 and no greater than `max_top_k`. The public `corpus_query` API has its own global default `limit=5`. |
| `search.max_top_k` | `50` | Hard cap applied to requested document, Knowledge Card, and multi-collection corpus result counts. Must be at least 1 and no smaller than `default_top_k`. |
| `search.vector_weight` | `0.65` | Nonnegative multiplier for each vector channel reciprocal rank in hybrid document search. Weights need not sum to 1; their ratio controls relative influence. It does not alter vector-only mode. |
| `search.keyword_weight` | `0.35` | Nonnegative multiplier for each keyword channel reciprocal rank in hybrid document search. It does not alter keyword-only mode. Knowledge Card hybrid retrieval uses equal channel reciprocal ranks instead of these two weights. |
| `search.rrf_k` | `60` | Positive denominator constant in reciprocal-rank fusion: each ranked channel contributes `weight / (rrf_k + rank)`. Larger values flatten differences between nearby ranks. Knowledge Card hybrid fusion also uses this constant. |
| `search.return_context_chars_per_chunk` | `2400` | Maximum Unicode characters of each result chunk returned when `include_text=true`. Must be at least 1. Truncation happens after ranking and is reported by the result; stored chunk text is unchanged. |

Hybrid scores are rank-fusion signals, not calibrated probabilities. Document
hybrid retrieval uses vector and FTS/BM25 channel ranks, making it possible to
combine channels whose raw scores are on different scales. Multi-collection
`corpus_query` performs another rank-based merge across collections so model
score scales are not compared directly.

Set an explicit `limit`/`top_k` in public requests when the result count matters.
`search.default_top_k` does not replace the public corpus default, while
`search.max_top_k` caps both explicit and default request counts.

## Optional converters

All converter settings are under `[media]`. External tools are opt-in: a path or
command must be configured before ragdbman invokes that tool. Programs are
launched directly without a shell, so shell quoting, pipes, redirections, aliases,
and variable expansion do not apply.

### PDF settings

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `media.pdf_backend` | `"auto"` | PDF extraction strategy: `auto`, `pypdf`, `mineru`, `marker`, or `pymupdf`. `auto` tries configured MinerU, then configured Marker, then built-in pypdf. It never selects PyMuPDF automatically. |
| `media.pdf_fallback` | `true` | If a selected/configured external backend or PyMuPDF fails, continue to the next applicable backend and eventually pypdf. It also permits pypdf's last-resort raw PDF text-stream recovery. False propagates the backend failure and disables raw recovery. Configuration errors such as a missing PyMuPDF installation are not hidden. |
| `media.marker_command` | unset | Executable path/name for Marker. Required when `pdf_backend="marker"`; in `auto`, Marker is simply skipped when unset. ragdbman supplies input, output directory, Markdown format, and pagination arguments. |
| `media.mineru_command` | unset | Executable path/name for MinerU. Required when `pdf_backend="mineru"`; in `auto`, MinerU is skipped when unset. It may be an absolute path or a command resolvable in the service's `PATH`. |
| `media.mineru_cli` | `"legacy"` | Select MinerU command contract: `legacy` uses `-p INPUT -o OUTPUT_DIR`; `parse` uses `parse INPUT --pages all -o OUTPUT.md`. Accepted values are only `legacy` and `parse`. |
| `media.mineru_extra_args` | `[]` | Extra MinerU arguments, represented as an array with one argument per element. They are appended after ragdbman's arguments. NUL, `-p...`, `-o...`, `--path`, `--output`, and `--pages` forms are rejected because ragdbman owns input/output paths and full-document page selection. |
| `media.tesseract_path` | unset | Tesseract executable used for standalone image OCR and for blank pages when `pdf_backend="pymupdf"`. The command contract is `INPUT stdout`. pypdf does not render pages or invoke OCR. |

Backend details:

- `pypdf` is the built-in, text-oriented backend and needs no command setting.
- `pymupdf` requires the separately installed `pymupdf` extra and has a separate
  licensing boundary. When Tesseract is configured, blank pages are rendered at
  200 DPI for OCR.
- Marker is called as `INPUT --output_dir DIR --output_format markdown
  --paginate_output`.
- MinerU output must contain a Markdown file; extracted images may be moved into
  the source sidecar tree when sidecars are enabled.
- Password-protected PDFs requiring a nonempty password are unsupported.

### Audio and video

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `media.ffmpeg_path` | `"/usr/bin/ffmpeg"` | FFmpeg executable. Audio/video inputs are converted to mono 16 kHz WAV before transcription. This path is used only when transcription is requested. |
| `media.whisper_backend` | `"whisper_cpp"` | Selects the command-line and JSON contract: `whisper_cpp`, `faster_whisper`, or `external_command`. It does not install or discover a program. |
| `media.whisper_command` | unset | Executable path/name enabling audio/video transcription. If unset, supported media extensions report that transcription is not configured. |
| `media.whisper_model_path` | unset | Optional model argument. For `whisper_cpp`, it is expanded as a filesystem path and passed with `-m`; for `faster_whisper`, it is passed as the `--model` value and may be whatever that CLI accepts. It is unused by `external_command`. |
| `media.transcription_language` | `"auto"` | Language string passed directly to the selected Whisper command (`-l` or `--language`), or as the second positional argument to `external_command`. This is separate from `defaults.locale`. |
| `media.keep_extracted_audio` | `false` | If true, copy the normalized WAV beside the original input as `<stem>.extracted.wav` after successful transcription. The scratch copy is still temporary. Be aware that later scans may discover this new file. |

Whisper contracts are:

- `whisper_cpp`: `-f WAV --output-json --output-file BASE -l LANG`, plus optional
  `-m MODEL`. ragdbman reads `BASE.json`; segments use millisecond
  `transcription[].offsets`.
- `faster_whisper`: `WAV --output_format json --output_dir DIR --language LANG`,
  plus optional `--model MODEL`. ragdbman reads `audio.json`; `segments` times
  are seconds.
- `external_command`: `COMMAND WAV LANG`. The command must print a JSON object
  with second-based `segments` to standard output.

### Office, OCR, and processes

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `media.libreoffice_path` | unset | LibreOffice/soffice executable enabling legacy `.doc`, `.ppt`, `.xls`, and `.rtf` conversion. It runs headless with a private user profile and converts into a private scratch directory before built-in extraction. |
| `media.subprocess_timeout_seconds` | `600` | Positive per-process timeout applied separately to FFmpeg, Whisper, Tesseract, LibreOffice, MinerU, and Marker invocations. Timeout kills ragdbman's owned process group and reports extraction failure. |
| `media.scratch_dir` | unset | Parent directory for private `ragdbman-*` converter workspaces. Omitted uses the operating system temporary directory. Configure a shared/visible parent when a containerized converter must access ragdbman's input/output paths. The parent is created if necessary. |

Scratch directories are normally removed at the end of successful, failed, or
cancelled extraction. `defaults.preserve_artifacts` currently does not change
this. A forced process exit can leave a workspace behind.

External commands inherit only an allowlisted environment (`PATH`, `HOME`, a few
runtime/temp variables) plus `GIO_USE_VFS=local`; provider/model secrets are not
passed through automatically. If a trusted converter needs more environment,
use a controlled wrapper executable that loads its own settings. Do not put a
shell command line into a `*_path` or `*_command` value.

Example:

```toml
[media]
pdf_backend = "auto"
pdf_fallback = true
mineru_cli = "legacy"
mineru_extra_args = []
ffmpeg_path = "/usr/bin/ffmpeg"
subprocess_timeout_seconds = 600
transcription_language = "auto"
whisper_backend = "whisper_cpp"
keep_extracted_audio = false

# Enable only installed tools that you intend to use.
libreoffice_path = "/usr/bin/soffice"
tesseract_path = "/usr/bin/tesseract"
marker_command = "/opt/marker/bin/marker_single"
mineru_command = "mineru"
whisper_command = "/usr/local/bin/whisper-cli"
whisper_model_path = "/models/ggml-model.bin"
scratch_dir = "/var/tmp/ragdbman-converters"
```

See [PDF backends](PDF_BACKENDS.md) for installation and backend-specific
examples.

## Source graph configuration

The `[graph]` section applies only to `source_code` collections. General document
and Knowledge Card collections are unaffected.

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `graph.enabled` | `true` | Build and maintain deterministic Tree-sitter source graphs, use AST-aware source chunking when parsing succeeds, enable graph traversal, and enrich source-code search results unless the request disables enrichment. False leaves ordinary text indexing/search available. |
| `graph.max_file_size_mb` | `4` | Per-file graph parsing cap in MiB, from 1 through 64. A larger source can still be text-indexed if it is below `defaults.max_file_size_mb`; only its graph status becomes `size_limit`. |
| `graph.max_entities_per_file` | `5000` | Maximum extracted graph entities per source, from 1 through 50,000. Reaching the budget marks the graph partial/truncated. |
| `graph.max_relationships_per_file` | `20000` | Maximum relationship/import observations per source, from 1 through 100,000. Reaching the budget marks the graph partial/truncated. |
| `graph.max_parse_nodes` | `200000` | Maximum syntax nodes visited/extracted per source, from 100 through 1,000,000. It bounds graph work independently of the parser timeout and other budgets. |
| `graph.parse_timeout_ms` | `2000` | Native Tree-sitter parse timeout per file in milliseconds, from 1 through 10,000. It does not limit the rest of extraction, chunking, embedding, or database writing. |
| `graph.search_context_limit` | `8` | Maximum bounded graph-context items attached during ordinary source-code search enrichment, from 1 through 50. It does not set the result count of explicit `corpus_graph` traversal requests. |

When a graph budget is reached, ragdbman retains partial graph data and reports a
truncated status; it does not treat partial static analysis as a complete runtime
call graph. Unsupported languages and malformed syntax still receive ordinary
source text indexing. Configuration changes take effect after restart, and a
scan/rebuild is needed to regenerate already stored graph data where applicable.

See [Source graph](SOURCE_GRAPH.md#setup-and-scope) for supported grammars,
resolution guarantees, storage, and traversal behavior.

## Logging

| Setting | Default | Meaning and constraints |
|---|---:|---|
| `logging.level` | `"info"` | Base diagnostic verbosity. Accepted values: `critical`, `error`, `warning`, `warn`, `info`, `verbose`, `debug`, and `trace`. `warn` is an alias for `warning`. |

`TRACE` is custom level 5. `VERBOSE` is custom level 15, between `DEBUG` and
`INFO`. Configuration updates both application logger levels and existing root
handler thresholds.

| Level | Additional information |
|---|---|
| `info` | Startup, discovery, periodic progress, final results, and cleanup. |
| `verbose` | Per-file indexing outcomes. |
| `debug` | Extraction/chunk/write timings, embedding batch counts and queue waits, converter resolution/exit status/byte counts, and exception tracebacks. |
| `trace` | Reader reuse, embedding queue details, and batched vocabulary metrics. |

Raw HTTP/MCP payloads, document text, embeddings, and authorization headers are
not intentionally logged. Paths, filenames, converter diagnostics, and the last
portion of converter stdout/stderr on failure can still be sensitive. Protect
logs accordingly.

## Complete example

The following explicit file is equivalent to the built-in TOML defaults. Optional
converter paths are omitted because TOML has no null literal.

```toml
[server]
bind = "127.0.0.1"
port = 8765
mcp_path = "/mcp"
mcp_admin_enabled = false
mcp_default_collections = []
web_auth_mode = "local"
allow_remote_bind = false
shutdown_grace_seconds = 5
shutdown_timeout_seconds = 30

[storage]
data_dir = "~/.local/share/ragdbman"
registry_path = "~/.config/ragdbman/collections.json"
temp_dir = "~/.local/share/ragdbman/tmp"
allowed_source_roots = []
audit_log_retention_days = 365
markdown_sidecar_enabled = true
markdown_sidecar_dir_name = ".ragdbman"

[ollama]
base_url = "http://127.0.0.1:11434"
embedding_model = "bge-m3:567m"
source_code_embedding_model = "unclemusclez/jina-embeddings-v2-base-code:f16"
keep_alive = "24h"
request_timeout_seconds = 300
embedding_batch_size = 32
max_concurrent_embedding_requests = 4
health_check_seconds = 30

[ollama.bge_m3_options]

[defaults]
chunk_size_tokens = 256
chunk_overlap_tokens = 64
scan_batch_size = 100
max_concurrent_files = 4
max_file_size_mb = 500
recursive_scan = true
follow_symlinks = false
store_derived_text = true
preserve_artifacts = true
index_hidden_files = false
allow_approximate_tokenizer = false
locale = "en"

[source_code]
chunk_size_tokens = 400
chunk_overlap_tokens = 60

[graph]
enabled = true
max_file_size_mb = 4
max_entities_per_file = 5000
max_relationships_per_file = 20000
max_parse_nodes = 200000
parse_timeout_ms = 2000
search_context_limit = 8

[search]
default_top_k = 8
max_top_k = 50
vector_weight = 0.65
keyword_weight = 0.35
rrf_k = 60
return_context_chars_per_chunk = 2400

[media]
pdf_backend = "auto"
pdf_fallback = true
ffmpeg_path = "/usr/bin/ffmpeg"
whisper_backend = "whisper_cpp"
transcription_language = "auto"
keep_extracted_audio = false
mineru_cli = "legacy"
mineru_extra_args = []
subprocess_timeout_seconds = 600

[security]
allow_file_uri_links = true
allow_http_source_urls = true
allow_arbitrary_paths_from_mcp = false

[logging]
level = "info"
```

To make `mcp_allowed_collections` explicit, add it under `[server]`; to enable an
optional converter, add its setting under `[media]`. For example:

```toml
[server]
mcp_default_collections = ["manuals"]
mcp_allowed_collections = ["manuals", "procedures"]

[storage]
allowed_source_roots = ["~/Documents", "/srv/knowledge"]
```
