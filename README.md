# datarhei MediaCore Python Client
For rapid development of Python applications around [datarhei Core](https://github.com/datarhei/core) / MediaCore.
Requires Python 3.11+ and datarhei Core v16.10+.

---

-   [Features](#features)
-   [Install](#install)
-   [Usage](#usage)
-   [API definitions](#api-definitions)
    -   [General](#general)
    -   [Cluster](#cluster)
    -   [Cluster Database](#cluster-database)
    -   [Cluster IAM](#cluster-iam)
    -   [Cluster Node](#cluster-node)
    -   [Cluster Process](#cluster-process)
    -   [Config](#config)
    -   [Events](#events)
    -   [Filesystem](#filesystem)
    -   [IAM](#iam)
    -   [Log](#log)
    -   [Metadata](#metadata)
    -   [Metrics](#metrics)
    -   [Process](#process)
    -   [Process Playout (commercial extension)](#process-playout-commercial-extension)
    -   [Zones](#zones)
    -   [Report](#report)
    -   [RTMP](#rtmp)
    -   [Session](#session)
    -   [Skills](#skills)
    -   [SRT](#srt)
    -   [Widget](#widget)
    -   [Misc](#misc)
-   [Examples](#examples)
    -   [GET token data](#get-token-data)
    -   [GET processes](#get-processes)
    -   [GET/POST/PUT/DELETE process](#post-process)
-   [API models](#api-models)
-   [Error handling](#error-handling)
-   [Developing & testing](#developing--testing)
-   [Changelog](#changelog)
-   [Contributing](#contributing)
-   [Licence](#licence)

## Features
-   Async & sync support
-   Async event streaming (SSE / NDJSON) as endless async generators
-   Request & response validation
-   Retries and timeout settings per request
-   Automatic `JWT` renewal (+ public `refresh()`/`arefresh()`, one-shot `401` auto-retry)
-   [pydantic Models](https://pydantic-docs.helpmanual.io/)
-   [HTTPX](https://www.python-httpx.org/)

## Install

### Latest
```sh
pip install https://github.com/datarhei/core-client-python/archive/refs/heads/main.tar.gz
```

### Specific version
```sh
pip install https://github.com/datarhei/core-client-python/archive/refs/tags/{release_tag}.tar.gz
```
*`{release_tag}` like `1.0.0`*

## Usage

### Preferred import path

```python
from datarhei.mediacore import MediaCoreClient, AsyncMediaCoreClient
```

`core_client` is still supported as a backward-compatible alias during migration.

#### Init arguments

-   `base_url: str`
-   **optional: basic auth jwt**
    `username: str = None, password: str = None`
-   **optional: token injection**
    `access_token: str = None, refresh_token: str = None`
-   **optional: httpx global settings**
    `retries: int = 3, timeout: float = 10.0`

#### Sync

```python
from datarhei.mediacore import MediaCoreClient

client = MediaCoreClient(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

about = client.about_get()
print(about)
```

#### Async

```python
import asyncio
from datarhei.mediacore import AsyncMediaCoreClient

client = AsyncMediaCoreClient(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

async def main():
    about = await client.about_get()
    print(about)

asyncio.run(main())
```

## API definitions

> **Note on `domain` vs. `domainpattern` (IAM domains / cluster)**
>
> - **List endpoints** (`v3_process_get_list`, `v3_cluster_process_get_list`,
>   `v3_report_get_process`): `domain` has **no effect** — the list handlers never read
>   it and check every process against its own domain instead. To filter a list by
>   domain, use `domainpattern` (a glob).
> - **Detail endpoints** (`v3_process_get`, `…_get_probe`, `…_get_state`, …): a
>   domain-scoped process returns `404` unless the matching `domain` is passed —
>   even when the id was taken from a list response.

### General

-   `GET` /api

    ```python
    about()
    ```

-   `POST` /api/graph/query

    ```python
    graph_query(query: GraphQuery)
    ```
    *Model: [GraphQuery](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/graph_query.py)*

#### Token refresh (long-running applications)

```python
client.refresh()          # sync: refresh the access token now (re-login fallback)
await client.arefresh()   # async
```

Tokens are also renewed lazily before each request. In addition, every request
transparently retries **once** on a `401` (access token invalidated server-side by a
restart or secret rotation). Streaming methods are exempt — handle `401` in your
reconnect loop via `arefresh()`.

### Events

-   `POST` /api/v3/events

    ```python
    v3_events_post(filters: EventFilters)
    ```

-   `POST` /api/v3/events/media/{type}

    ```python
    v3_events_post_media(type: str, glob: str = "")
    ```
    For the continuous response, use the async `v3_events_media_stream` below.

#### Event streaming (async)

The event endpoints are **endless streams**. On the `AsyncClient` they are exposed as
async generators that yield event by event (no read timeout). The default delivery is
a lightweight `(event_type, data_str)` tuple — **no per-event validation** (a busy
cluster emits thousands of events per second). Pass `model=` for typed events
(`LogEvent` for the log streams, `ProcessEvent` for the process streams, and
`MediaEvent` for the media stream), or
`frame=False` for raw lines.

Streaming methods (async only):

-   `v3_events_stream(filters=…, frame=True, model=None)` → `POST /api/v3/events`
-   `v3_events_log_stream(filters=…)` → `POST /api/v3/events/log` (Core alias of `/api/v3/events`)
-   `v3_events_process_stream(filters=…)` → `POST /api/v3/events/process`
-   `v3_events_media_stream(type="mem", glob="/live/**", frame=True, model=None)` → `POST /api/v3/events/media/{type}`
-   `v3_cluster_events_stream(filters=…)` → `POST /api/v3/cluster/events`
-   `v3_cluster_events_log_stream(filters=…)` → `POST /api/v3/cluster/events/log` (Core alias of `/api/v3/cluster/events`)
-   `v3_cluster_events_process_stream(filters=…)` → `POST /api/v3/cluster/events/process`

```python
import asyncio
from datarhei.mediacore import AsyncMediaCoreClient
from datarhei.mediacore.base.models.v3 import EventFilters, ProcessEventFilter

async def main():
    client = AsyncMediaCoreClient(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
    await client.alogin()

    filters = EventFilters(filters=[ProcessEventFilter(type="progress")])
    async for event_type, data in client.v3_cluster_events_process_stream(filters=filters):
        print(event_type, data)   # data is the raw JSON line (str)

asyncio.run(main())
```

For media events, `type` selects the source (for example `mem` or `disk`), and
`glob` optionally filters its paths. The stream begins with a `list` event and
continues with changes; framed mode skips keepalives. Newer Core versions include
`files` on list events, with each file's `name` and modification time `ts` in
Unix milliseconds. Older versions provide `names` without `files`.

```python
from contextlib import aclosing
from datarhei.mediacore.base.models.v3 import MediaEvent

async def follow_media(client):
    async with aclosing(client.v3_events_media_stream(type="mem", glob="/live/**", model=MediaEvent)) as events:
        async for event_type, event in events:
            print(event.action, event.names, event.files)
```

For the log streams, `event` must name an existing component exactly (lowercased);
the other fields are regexes:

```python
from datarhei.mediacore.base.models.v3 import EventFilters, LogEventFilter

filters = EventFilters(filters=[LogEventFilter(event="iam", level="debug")])
async for _, data in client.v3_cluster_events_log_stream(filters=filters):
    print(json.loads(data))
```

Notes:

-   **Filter models:** `LogEventFilter` for the log-event streams
    (`/api/v3/events`, `/api/v3/events/log`, `/api/v3/cluster/events`,
    `/api/v3/cluster/events/log`); `ProcessEventFilter` (filter by `type`, `domain`,
    `pid`, `core_id`) for `/api/v3/events/process` and `/api/v3/cluster/events/process`.
    Omitting `filters` delivers **all** events (a firehose — filter tightly).
    Raw `dict` filters are also accepted.
-   **Filter values are case-insensitive, unanchored regexes** (e.g. `type="progress"`,
    `type="progress|report"`), AND-combined across fields — **except
    `LogEventFilter.event`**, which Core never compiles as a regex. It is matched as an
    exact, lowercased component name (`filter[strings.ToLower(f.Component)]`, then a
    plain map lookup on the event's component), so a name that does not exist silently
    drops *every* event. The components a Core emits are values like `iam`, `http`,
    `filesystem`, `processlimiter`, `cluster` — not process or report names. A
    `LogEventFilter` without `event` builds the key `""` and matches nothing, so always
    set it. `data` additionally requires the key to **exist** on the event.
-   **Wire format:** the streams request NDJSON (`accept: application/x-json-stream`)
    and therefore yield `("message", data_str)`, with the component inside the JSON as
    `event`. Core's log endpoints would default to SSE, but its SSE branch is broken for
    a cluster — it serializes an empty `LogEvent` for every event. Pass
    `accept=SSE` (from `core_client.base.api._stream`) for the SSE framing, where
    `event_type` is the component. Keepalives are dropped in framed mode and passed
    through with `frame=False`.
-   **Connect errors** (e.g. `401`) are raised as `CoreAPIError` on connection, so you
    can refresh and reconnect; network errors propagate as `httpx` exceptions.
-   **Reconnect is the caller's responsibility.** The generator ends normally on EOF; it
    does not retry. Wrap it in your own reconnect/backoff loop for long-running use, and
    call `await client.arefresh()` on a `401` before reconnecting.
-   Cancelling the task or calling `aclose()` on the generator closes the connection
    cleanly.

### Alias

Aliases are rewrite rules for the HTTP filesystems: a request whose path matches
`pattern` (a regular expression) is served with the content of `target`, which can
reference capture groups with `$1`, `${1}` or `${name}`. They are evaluated in list
order and the first match applies. The pattern is the ID of an alias; the client
percent-encodes it for the `/rule` endpoints, so pass it unescaped. Modifying
aliases requires a superuser (`403` otherwise).

```python
from datarhei.mediacore.base.models.v3 import Alias

client.v3_alias_post(alias=Alias(pattern=r"^/live/(?P<name>[^/]+)\.m3u8$",
                                 target="/memfs/${name}/index.m3u8"))
client.v3_alias_delete(pattern=r"^/live/(?P<name>[^/]+)\.m3u8$")
```

-   `GET` /api/v3/alias

    ```python
    v3_alias_get_list()
    ```
    *Returns all aliases in evaluation order. Model: [Alias](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/alias.py)*

-   `PUT` /api/v3/alias

    ```python
    v3_alias_put_list(aliases: list[Alias])
    ```
    *Replaces all aliases; they are evaluated in the given order.*

-   `POST` /api/v3/alias

    ```python
    v3_alias_post(alias: Alias)
    ```
    *Appends an alias. `409` if the pattern already exists.*

-   `GET` /api/v3/alias/rule

    ```python
    v3_alias_get(pattern: str)
    ```

-   `PUT` /api/v3/alias/rule

    ```python
    v3_alias_put(pattern: str, alias: Alias)
    ```
    *Replaces the alias with the given pattern; its position is kept.*

-   `DELETE` /api/v3/alias/rule

    ```python
    v3_alias_delete(pattern: str)
    ```
    *Returns a string.*

### Cluster

-   `GET` /api/v3/cluster

    ```python
    v3_cluster_get()
    ```

-   `GET` /api/v3/cluster/healthy

    ```python
    v3_cluster_get_healthy()
    ```

-   `GET` /api/v3/cluster/deployments

    ```python
    v3_cluster_get_deployments()
    ```

-   `GET` /api/v3/cluster/fs/{storage}

    ```python
    v3_cluster_fs_get_file_list(storage: str, glob: str = "", sort: str = "", order: str = "")
    ```

-   `GET` /api/v3/cluster/snapshot

    ```python
    v3_cluster_get_snapshot()
    ```

-   `POST` /api/v3/cluster/events

    ```python
    v3_cluster_post_events(filters: EventFilters)
    ```
    *Model: [EventFilters](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/event_filters.py)*

-   `PUT` /api/v3/cluster/transfer/{id}

    ```python
    v3_cluster_put_transfer(id: str)
    ```

-   `PUT` /api/v3/cluster/leave

    ```python
    v3_cluster_put_leave()
    ```


### Cluster Alias

The same alias API, applied to the whole cluster.

-   `GET` /api/v3/cluster/alias

    ```python
    v3_cluster_alias_get_list()
    ```
    *Returns all aliases in evaluation order. Model: [Alias](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/alias.py)*

-   `PUT` /api/v3/cluster/alias

    ```python
    v3_cluster_alias_put_list(aliases: list[Alias])
    ```
    *Replaces all aliases; they are evaluated in the given order.*

-   `POST` /api/v3/cluster/alias

    ```python
    v3_cluster_alias_post(alias: Alias)
    ```
    *Appends an alias. `409` if the pattern already exists.*

-   `GET` /api/v3/cluster/alias/rule

    ```python
    v3_cluster_alias_get(pattern: str)
    ```

-   `PUT` /api/v3/cluster/alias/rule

    ```python
    v3_cluster_alias_put(pattern: str, alias: Alias)
    ```
    *Replaces the alias with the given pattern; its position is kept.*

-   `DELETE` /api/v3/cluster/alias/rule

    ```python
    v3_cluster_alias_delete(pattern: str)
    ```
    *Returns a string.*

### Cluster Database

-   `GET` /api/v3/cluster/db/locks

    ```python
    v3_cluster_db_get_lock_list()
    ```

-   `GET` /api/v3/cluster/db/policies

    ```python
    v3_cluster_db_get_policy_list()
    ```

-   `GET` /api/v3/cluster/db/process

    ```python
    v3_cluster_db_get_process_list()
    ```

-   `GET` /api/v3/cluster/db/map/process

    ```python
    v3_cluster_db_get_process_map()
    ```

-   `GET` /api/v3/cluster/db/map/reallocate

    ```python
    v3_cluster_db_get_reallocate_map()
    ```

-   `GET` /api/v3/cluster/db/process/{id}

    ```python
    v3_cluster_db_get_process(id: str, domain: str = "")
    ```

-   `GET` /api/v3/cluster/db/kv

    ```python
    v3_cluster_db_get_kv()
    ```

-   `GET` /api/v3/cluster/db/node

    ```python
    v3_cluster_db_get_node_list()
    ```

-   `GET` /api/v3/cluster/db/user

    ```python
    v3_cluster_db_get_user_list()
    ```

-   `GET` /api/v3/cluster/db/user/{name}

    ```python
    v3_cluster_db_get_user(name: str)
    ```

### Cluster IAM

-   `GET` /api/v3/cluster/iam/user

    ```python
    v3_cluster_iam_get_user_list(domain: str = "")
    ```

-   `POST` /api/v3/cluster/iam/user

    ```python
    v3_cluster_iam_post_user(config: IamUser)
    ```
    *Model: [IamUser](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user.py)*


-   `GET` /api/v3/cluster/iam/user/{name}

    ```python
    v3_cluster_iam_get_user(name: str)
    ```

-   `PUT` /api/v3/cluster/iam/user/{name}

    ```python
    v3_cluster_iam_put_user(name: str, domain: str = "", config: IamUser)
    ```
    *Model: [IamUser](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user.py)*


-   `PUT` /api/v3/cluster/iam/user/{name}/policies

    ```python
    v3_cluster_iam_put_user_policy_list(name: str, domain: str = "", config: IamUserPolicyList)
    ```
    *Model: [IamUserPolicyList](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user_policy_list.py)*


-   `DELETE` /api/v3/cluster/iam/user/{name}

    ```python
    v3_cluster_iam_delete_user(name: str)
    ```

-   `GET` /api/v3/cluster/iam/policies

    ```python
    v3_cluster_iam_get_policy_list()
    ```

-   `GET` /api/v3/cluster/iam/reload

    ```python
    v3_cluster_iam_get_reload()
    ```

### Cluster Node

-   `GET` /api/v3/cluster/node

    ```python
    v3_cluster_node_get_list()
    ```

-   `GET` /api/v3/cluster/node/{id}
    ```python
    v3_cluster_node_get(id: str)
    ```

-   `GET` /api/v3/cluster/node/{id}/files
    ```python
    v3_cluster_node_get_files(id: str)
    ```

-   `GET` /api/v3/cluster/node/{id}/process
    ```python
    v3_cluster_node_get_process_list(id: str, filter: str = "", reference: str = "", process_ids: str = "", idpattern: str = "", refpattern: str = "", ownerpattern: str = "", domainpattern: str = "", zonepattern: str = "")
    ```
    *`id` is the node; the comma separated process-id filter is `process_ids` (sent as the `id` query parameter).*

-   `GET` /api/v3/cluster/node/{id}/version
    ```python
    v3_cluster_node_get_version(id: str)
    ```

### Cluster Process

-   `GET` /api/v3/cluster/process

    ```python
    v3_cluster_process_get_list(domain: str = "", filter: str = "", reference: str = "", id: str = "", idpattern: str = "", refpattern: str = "", ownerpattern: str = "", domainpattern: str = "", zonepattern: str = "")
    ```

-   `POST` /api/v3/cluster/process
    ```python
    v3_cluster_process_post(config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*


-   `GET` /api/v3/cluster/process/{id}
    ```python
    v3_cluster_process_get(id: str, domain: str = "", filter: str = "")
    ```

-   `GET` /api/v3/cluster/process/{id}/config
    ```python
    v3_cluster_process_get_config(id: str, domain: str = "")
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*

-   `GET` /api/v3/cluster/process/{id}/state
    ```python
    v3_cluster_process_get_state(id: str, domain: str = "")
    ```
    *Model: [ProcessState](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_state.py)*

-   `GET` /api/v3/cluster/process/{id}/report
    ```python
    v3_cluster_process_get_report(id: str, created_at: int = "", exited_at: int = "", domain: str = "")
    ```
    *Model: [ProcessReport](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_report.py)*

-   `PUT` /api/v3/cluster/process/{id}
    ```python
    v3_cluster_process_put(id: str, config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*

-   `DELETE` /api/v3/cluster/process/{id}
    ```python
    v3_cluster_process_delete(id: str, domain: str = "")
    ```

-   `PUT` /api/v3/cluster/process/{id}/command
    ```python
    v3_cluster_process_put_command(id: str, command: ProcessCommandAction, domain: str = "", reason: str = "")
    ```
    *Model: [ProcessCommandAction](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_command.py)*
    *`reason` is optional (`stop`, `restart`, `reload`); Core writes it into the process report as the last log line, `Details: <reason>`.*


-   `GET` /api/v3/cluster/process/{id}/metadata/{key}
    ```python
    v3_cluster_process_get_metadata(id: str, key: str, domain: str = "")
    ```

-   `PUT` /api/v3/cluster/process/{id}/metadata/{key}
    ```python
    v3_cluster_process_put_metadata(id: str, domain: str = "", key: str, data: Metadata)
    ```
    *Model: [Metadata](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/metadata.py)*

-   `GET` /api/v3/cluster/process/{id}/probe
    ```python
    v3_cluster_process_get_probe(id: str, domain: str = "")
    ```

-   `POST` /api/v3/cluster/process/probe
    ```python
    v3_cluster_process_post_probe(config: ProcessConfig, coreid: str = "")
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*


### Config

-   `GET` /api/v3/config

    ```python
    v3_config_get()
    ```

-   `PUT` /api/v3/config
    ```python
    v3_config_put(config: Config)
    ```
    *Model: [Config](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/config.py)*


-   `GET` /api/v3/config/reload
    ```python
    v3_config_reload()
    ```

### Filesystem

-   `GET` /api/v3/fs

    ```python
    v3_fs_get_list()
    ```

-   `PUT` /api/v3/fs
    ```python
    v3_fs_put(source: str, target: str, operation: FilesystemOperationOrder, bandwidth_limit_kbit: int = None)
    ```
    *Model: [FilesystemOperationOrder](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/filesystem_operation_order.py)*


-   `GET` /api/v3/fs/{storage}
    ```python
    v3_fs_get_file_list(storage=str, glob: str = "", size_min: str = "", size_max: str = "", lastmod_start: str = "", lastmod_end: str = "", sort: str = "", order: str = "")
    ```

-   `GET` /api/v3/fs/{storage}/{path}
    ```python
    v3_fs_get_file(storage: str, path: str, filename: str = "")
    ```

-   `HEAD` /api/v3/fs/{storage}/{path}
    ```python
    v3_fs_get_file_exists(storage: str, path: str, filename: str = "")
    ```

    Both methods accept `filename` to set the response's `Content-Disposition` filename. The HEAD method returns the response headers.

-   `PUT` /api/v3/fs/{storage}/{path}
    ```python
    v3_fs_put_file(storage: str, path: str, data: bytes)
    ```

-   `DELETE` /api/v3/fs/{storage}
    ```python
    v3_fs_delete_file_list(storage: str, glob: str = "", size_min: str = "", size_max: str = "", lastmod_start: str = "", lastmod_end: str = "")
    ```
    *Deletes multiple files by glob (requires Core v16.20.0+).*

-   `DELETE` /api/v3/fs/{storage}/{path}
    ```python
    v3_fs_delete_file(storage: str, path: str)
    ```

### IAM

-   `GET` /api/v3/iam/user

    ```python
    v3_iam_get_user_list()
    ```

-   `POST` /api/v3/iam/user

    ```python
    v3_iam_post_user(config: IamUser, domain: str = "")
    ```
    *Model: [IamUser](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user.py)*

-   `GET` /api/v3/iam/user/{name}

    ```python
    v3_iam_get_user(name: str, domain: str = "")
    ```

-   `PUT` /api/v3/iam/user/{name}

    ```python
    v3_iam_put_user(name: str, domain: str = "", config: IamUser)
    ```
    *Model: [IamUser](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user.py)*

-   `PUT` /api/v3/iam/user/{name}/policies

    ```python
    v3_iam_put_user_policy_list(name: str, domain: str = "", config: IamUserPolicyList)
    ```
    *Model: [IamUser](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/iam_user_policy_list.py)*


-   `DELETE` /api/v3/iam/user/{name}

    ```python
    v3_iam_delete_user(name: str)
    ```

### Log

-   `GET` /api/v3/log

    ```python
    v3_log_get(format: str = "console")
    ```

### Metadata

-   `GET` /api/v3/metadata/{key}

    ```python
    v3_metadata_get(key: str)
    ```

-   `PUT` /api/v3/metadata/{key}
    ```python
    v3_metadata_put(key: str, data: Metadata)
    ```
    *Model: [Metadata](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/metadata.py)*


### Metrics

-   `GET` /api/v3/metrics

    ```python
    v3_metrics_get()
    ```

-   `POST` /api/v3/metrics

    ```python
    v3_metrics_post(config: Metrics)
    ```
    *Model: [Metrics](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/metrics.py)*

### Process

-   `GET` /api/v3/process

    ```python
    v3_process_get_list(domain: str = "", filter: str = "", reference: str = "", id: str = "", idpattern: str = "", refpattern: str = "", ownerpattern: str = "", domainpattern: str = "", zonepattern: str = "")
    ```

-   `POST` /api/v3/process
    ```python
    v3_process_post(config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*

-   `GET` /api/v3/process/{id}
    ```python
    v3_process_get(id: str, domain: str = "", filter: str = "")
    ```

-   `PUT` /api/v3/process/{id}
    ```python
    v3_process_put(id: str, domain: str = "", config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*

-   `DELETE` /api/v3/process/{id}
    ```python
    v3_process_delete(id: str, domain: str = "", purge: bool = True)
    ```
    *`purge` also deletes the files the process created (Core's default); pass `purge=False` to keep them.*

-   `PUT` /api/v3/process/{id}/command
    ```python
    v3_process_put_command(id: str, command: ProcessCommandAction, domain: str = "", reason: str = "")
    ```
    *Model: [ProcessCommandAction](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_command.py)*
    *`reason` is optional (`stop`, `restart`, `reload`); Core writes it into the process report as the last log line, `Details: <reason>`.*

-   `GET` /api/v3/process/{id}/config
    ```python
    v3_process_get_config(id: str, domain: str = "")
    ```

-   `GET` /api/v3/process/{id}/metadata/{key}
    ```python
    v3_process_get_metadata(id: str, domain: str = "", key: str)
    ```

-   `PUT` /api/v3/process/{id}/metadata/{key}
    ```python
    v3_process_put_metadata(id: str, domain: str = "", key: str, data: Metadata)
    ```
    *Model: [Metadata](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/metadata.py)*

-   `GET` /api/v3/process/{id}/probe
    ```python
    v3_process_get_probe(id: str, domain: str = "")
    ```

-   `POST` /api/v3/process/probe
    ```python
    v3_process_post_probe(config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*
    *Probes a process config directly (requires Core v16.20.0+).*

-   `POST` /api/v3/process/validate
    ```python
    v3_process_post_validate(config: ProcessConfig)
    ```
    *Model: [ProcessConfig](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_config.py)*
    *Validates a process config (requires Core v16.20.0+).*

-   `PUT` /api/v3/process/{id}/report
    ```python
    v3_process_put_report(id: str, report: ProcessReport, domain: str = "")
    ```
    *Model: [ProcessReport](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/process_report.py)*

-   `GET` /api/v3/process/{id}/report
    ```python
    v3_process_get_report_list(id: str, domain: str = "", created_at: str = "", exited_at: str = "")
    ```

-   `GET` /api/v3/process/{id}/state
    ```python
    v3_process_get_state(id: str, domain: str = "")
    ```

### Process Playout (commercial extension)

The methods take a process `id`, an `input_id` and an optional `domain`. Cluster methods use
`/api/v3/cluster/process/{id}/playout/{input_id}` and the local methods use
`/api/v3/process/{id}/playout/{input_id}`.

| Route suffix | Local method | Cluster method | Additional arguments |
|---|---|---|---|
| `GET /status` | `v3_process_get_playout_input_status` | `v3_cluster_process_get_playout_input_status` | |
| `GET /keyframe/{input_name}` | `v3_process_get_playout_input_keyframe` | `v3_cluster_process_get_playout_input_keyframe` | `input_name` |
| `POST /errorframe/{input_name}` | `v3_process_post_playout_input_errorframe_name` | `v3_cluster_process_post_playout_input_errorframe_name` | `input_name`, `image` (bytes) |
| `GET /errorframe/encode` | `v3_process_get_playout_input_errorframe_encode` | `v3_cluster_process_get_playout_input_errorframe_encode` | |
| `GET /reopen` | `v3_process_get_playout_input_reopen` | `v3_cluster_process_get_playout_input_reopen` | |
| `PUT /loop` | `v3_process_put_playout_input_loop` | `v3_cluster_process_put_playout_input_loop` | `command` (`PlayoutLoopCommand`) |

Keyframes are returned as bytes. A loop command such as `{"command": "start", "timeout": 30}`
starts a 30-second loop, and `{"command": "stop"}` stops it. A timeout of zero leaves
the loop running until stopped. `PlayoutStatus.loop_end` is a Unix timestamp in seconds.

`v3_process_put_playout_input_stream` is available for older Core versions that expose `/stream`.

### Zones

Zones use `/api/v3/zone` and `/api/v3/cluster/zone`. Create and update requests take
a `Zone` or a dict with its fields. Lists and detail responses contain `ZoneInfo`,
which includes current usage and the process count. Use `id="$default"` to get or update the default zone.
Creating, updating and deleting zones requires a Core superuser.

| Operation | Local method | Cluster method |
|---|---|---|
| List | `v3_zone_get_list()` | `v3_cluster_zone_get_list()` |
| Get | `v3_zone_get(id=…)` | `v3_cluster_zone_get(id=…)` |
| Create | `v3_zone_post(zone=…)` | `v3_cluster_zone_post(zone=…)` |
| Update limits | `v3_zone_put(id=…, zone=…)` | `v3_cluster_zone_put(id=…, zone=…)` |
| Delete | `v3_zone_delete(id=…)` | `v3_cluster_zone_delete(id=…)` |

### Report

-   `GET` /api/v3/report/process

    ```python
    v3_process_get_report(idpattern: str = "", refpattern: str = "", state: str = "", fromdate: int = "", todate: int = "")
    ```

### RTMP

-   `GET` /api/v3/rtmp

    ```python
    v3_rtmp_get()
    ```

-   `GET` /api/v3/rtmp/channels

    ```python
    v3_rtmp_get_channels()
    ```
    *Model: [RtmpChannel](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/rtmp_channel.py) — the detailed listing; `v3_rtmp_get` returns names only*

-   `PUT` /api/v3/rtmp/disconnect

    ```python
    v3_rtmp_put_disconnect(path: str = "")
    ```
    *Disconnects the sessions of `path`; `*` disconnects all. Returns a string.*

### Session

-   `GET` /api/v3/session

    ```python
    v3_session_get(collectors: str)
    ```

-   `GET` /api/v3/session/active
    ```python
    v3_session_get_active(collectors: str)
    ```

-   `PUT` /api/v3/session/token
    ```python
    v3_session_put_token(username: str, config: SessionToken)
    ```
    *Model: [SessionToken](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/session_token.py)*


### Skills

-   `GET` /api/v3/skills

    ```python
    v3_skills_get()
    ```

-   `GET` /api/v3/skills/reload
    ```python
    v3_skills_reload()
    ```

### SRT

-   `GET` /api/v3/srt

    ```python
    v3_srt_get()
    ```

-   `GET` /api/v3/srt/channels

    ```python
    v3_srt_get_channels()
    ```
    *Model: [SrtChannel](https://github.com/datarhei/core-client-python/blob/main/core_client/base/models/v3/srt_channel.py) — marked EXPERIMENTAL by Core*

-   `PUT` /api/v3/srt/disconnect

    ```python
    v3_srt_put_disconnect()
    ```
    *Disconnects all SRT sessions. Returns a string.*

### Widget

-   `GET` /api/v3/widget/process/{id}

    ```python
    v3_widget_get_process(id: str)
    ```

### Misc

- `GET` /ping

  ```python
  ping()
  ```

Additional options per request:
- `retries: int = default of class`
- `timeout: float = default of class`

## Examples

### GET token data

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")

token = client.login()
print(token)
```

### GET processes

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

process_list = client.v3_process_get_list()
for process in process_list:
    print(process.id)
```

### POST process

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

process_example = {
    "id": "my_proc",
    "reference": "my_ref",
    "input": [
        {
            "address": "testsrc=size=1280x720:rate=25",
            "id": "input_0",
            "options": ["-f", "lavfi", "-re"],
        }
    ],
    "options": ["-loglevel", "info"],
    "output": [
        {
            "address": "-",
            "id": "output_0",
            "options": ["-codec:v", "libx264", "-r", "25", "-f", "null"]
        }
    ]
}

post_process = client.v3_process_post(config=process_example)
print(post_process)
```

### GET process

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

get_process = client.v3_process_get(id="my_proc")
print(get_process)
```

### PUT process

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

process_example = {
    "id": "my_proc",
    "reference": "my_ref",
    "input": [
        {
            "address": "testsrc=size=1280x720:rate=25",
            "id": "input_0",
            "options": ["-f", "lavfi", "-re"],
        }
    ],
    "options": ["-loglevel", "debug"],
    "output": [
        {
            "address": "-",
            "id": "output_0",
            "options": ["-codec:v", "libx264", "-r", "25", "-f", "null"]
        }
    ]
}

put_process = client.v3_process_put(id="testproc", config=process_example)
print(put_process)
```

### DELETE process

```python
from core_client import Client

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

delete_process = client.v3_process_delete(id="testproc")
print(delete_process)
```

## API models

Models are located here:
-   `core_client/base/models/`
-   `core_client/base/models/v3`

```python
from core_client import Client
from core_client.base.models.v3 import ProcessConfig, ProcessConfigIO

client = Client(base_url="http://127.0.0.1:8080", username="admin", password="datarhei")
client.login()

put_process = client.v3_process_put(id="my_proc", config=ProcessConfig(
    id="my_proc",
    reference="my_ref",
    input=[
        ProcessConfigIO(
            address="testsrc2=rate=25:size=1280x720",
            id="input_0",
            options=["-re", "-f", "lavfi"]
        )
    ],
    options=["-loglevel", "error"],
    output=[
        ProcessConfigIO(
            address="-",
            id="output_0",
            options=["-codec:v", "libx264", "-r", "25", "-f", "null"]
        )
    ]
))
print(put_process)
```

For Core versions with zones, set `zone="my-zone"` on `ProcessConfig` when
creating or updating a process. Filter local or cluster process lists with
`zonepattern="my-zone"`; use `zonepattern="$default"` for the default zone.
Core can generate the process, input, and output IDs when they are omitted.

On newer Core versions, output cleanup rules can specify
`ProcessConfigIOCleanup(filesystem="mem", pattern="/foo_*.ts")`. The combined form
`ProcessConfigIOCleanup(pattern="mem:/foo_*.ts")` also works and is the form Core
currently returns in responses.

### Pydantic model exports:
-   `model.dict()` exports model to dict
-   `model.json()` exports model to json

### Pydantic parse object as model:
-   `parse_obj_as(ModelName, obj)`
-   `ModelName.parse_obj(obj)`
-   `ModelName(**obj)`

More details and options in the [pydantic docs](https://pydantic-docs.helpmanual.io/usage/models/#model-properties).

## Error handling
`raise_for_status()` is unused, but the exceptions are still available:

```python
try:
    process = client.v3_process_get_list()
except httpx.HTTPError as exc:
    print(f"Error while requesting {exc.request.url!r}.")
```

More in the [HTTPX docs](https://www.python-httpx.org/exceptions/).

## Developing & testing

### Clone

```sh
$ git clone datarhei/core-client-python
$ cd core-client-python && \
    pip install -r requirements-dev.txt
```

### Testing

#### Quick start with Docker (recommended)
```sh
$ make test              # unit tests only
$ make test-integration  # starts a fresh Core in Docker, runs integration tests, tears it down
$ make test-all          # both of the above
```
*`make test-integration` uses container `core-client-test` on port `8088` by default;
override with e.g. `make test-integration CORE_PORT=8080 CORE_IMAGE=datarhei/core:latest`.*

#### Unit tests (no backend required)
```sh
$ pytest
```
*Only `tests/unit` is collected by default.*

#### Start a [Core](https://github.com/datarhei/core) backend:
```sh
$ docker run -d --name core -p 8080:8080 datarhei/core:latest
```

#### Integration tests (require a running Core)
```sh
$ RUN_INTEGRATION_TESTS=1 CORE_URL=http://127.0.0.1:8080 \
    pytest tests/integration
```
Cluster integration tests additionally need `RUN_CLUSTER_TESTS=1` (and two nodes).
The suite expects a fresh Core with auth disabled; it enables JWT auth for the
run and restores the original state afterwards.
*Use `coverage html` to create an html report.*

#### Docker
```sh
$ docker build --build-arg PYTHON_VERSION=3.11 \
    -f tests/Dockerfile -t core_test .

$ docker run -it --rm \
    -e CORE_URL=http://192.168.1.1:8080 core_test
```
*Notice: 127.0.0.1 is the container itself.*

### Code checks

```sh
$ ruff check .
$ pre-commit run --all-files
```
*Requires `pip install -r requirements-dev.txt`.*

## Changelog

[Changelog](https://github.com/datarhei/core-client-python/blob/main/CHANGELOG.md)

## Contributing

Found a mistake or misconduct? Create a [issue](https://github.com/datarhei/core-client-python/issues) or send a pull-request.
Suggestions for improvement are welcome.

## Licence

[MIT](https://github.com/datarhei/core-client-python/blob/main/LICENSE)
