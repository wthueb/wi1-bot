# webhook

Part of the wi1-bot workspace. See the repo root README.

The service exposes Prometheus metrics, including HTTP, Arr event, transcode queue,
worker lifecycle, and rescan metrics, at `GET /metrics`.

## Language-filtered IMDb Popular list for Radarr

The webhook exposes `GET /lists/imdb/popular` for Radarr's **Custom Lists** import
list. Set its **List URL** to `http://<webhook-host>:9000/lists/imdb/popular` under
**Settings → Import Lists → Custom Lists** in Radarr. Radarr fetches this URL on its
import-list schedule and applies its own Automatic Add, root folder, quality profile,
monitoring, and search-on-add settings. The endpoint returns a JSON array of TMDb IDs
in the form `[{"id": 238}]`.

The list filters by the movie's **original language**, not audio tracks or translated
titles. Configure two-letter `OriginalLanguage` codes under `webhook` in the webhook
config file (or use `WB_WEBHOOK__IMDB_POPULAR_LIST__INCLUDE_LANGUAGES` and
`WB_WEBHOOK__IMDB_POPULAR_LIST__EXCLUDE_LANGUAGES` with JSON arrays):

```yaml
webhook:
  imdb_popular_list:
    include_languages: [en, ja]
    exclude_languages: []
```

An empty include list allows all languages; the exclude list removes matching movies.
Both can be used together, but overlapping codes are rejected at startup. With both
lists empty, the endpoint returns the complete upstream list. The webhook fetches
`https://api.radarr.video/v1/list/imdb/popular` for each request and returns HTTP 502
instead of a partial or empty list when the upstream feed is unavailable or malformed.
A valid list with no matches returns `[]`.

Leave Radarr's **Clean Library Level** disabled (the recommended default) unless you
intentionally want list changes to affect existing movies. The endpoint does not
authenticate callers; expose it only on a trusted network or behind a reverse proxy.

## Custom-format, quality, and revision downgrade cleanup

The webhook can poll every configured Radarr and Sonarr instance for completed downloads
that require manual interaction because they are no longer custom-format, quality, or
revision upgrades. Only warnings in the `importBlocked` or `importPending` state with a
rejection starting with one of these prefixes are cleaned up:

- `Not a Custom Format upgrade for existing`
- `Not an upgrade for existing`
- `Not a quality revision upgrade for existing`

The revision prefix covers Sonarr's `episode file(s)` and Radarr's `movie file(s)` messages.
Enable the worker in `webhook/config.yaml`:

```yaml
webhook:
  queue:
    poll_interval: 60
    cleanup:
      enabled: true
      manually_added: false
    manual_interaction_notifications:
      enabled: false
```

By default, cleanup protects downloads added directly to the download client and explicit
manual release grabs in Radarr/Sonarr, for both torrents and usenet. It checks Arr's grab
history by download ID: `InteractiveSearch` is protected, while `Rss`, `Search`,
`UserInvokedSearch` (Arr chooses a release after you click Search), and `ReleasePush`
(including Autobrr) remain eligible. Missing IDs, missing or ambiguous history, unknown
sources, and history lookup failures are also protected and left for manual review.

Set `manually_added: true` to bypass the origin check and clean up qualifying downgrades
regardless of origin, restoring the previous behavior. The environment override is
`WB_WEBHOOK__QUEUE__CLEANUP__MANUALLY_ADDED`.

Origin detection relies on what Arr records, not filenames, indexer names, or download
client names. It cannot distinguish a direct client re-add with an ID already associated
with an automatic grab, or a manual external API action recorded as an eligible source.
Older grab records without source metadata are preserved by default.

For torrents, cleanup makes Arr ignore the queue item but leaves the torrent and its data
in the download client so it can satisfy seed requirements. For usenet, cleanup removes
the item from both Arr and the download client, including its downloaded content. Neither
action blocklists the release or starts a replacement search. Other import warnings are
left for manual review.

## Manual-interaction Pushover notifications

Enable `webhook.queue.manual_interaction_notifications.enabled` for Pushover alerts.
An `importBlocked` item is eligible on the first poll that sees it, matching Arr's
native manual-interaction event. An `importPending` item is eligible when it is still
pending at least `webhook.queue.manual_interaction_notifications.import_pending_minutes`
after the worker first sees it pending (default 15 minutes), even without an Arr
warning. Set the delay to `0` for blocked-only alerts. Other download states do not
trigger these notifications.

Notifications and cleanup are independently configurable and both default to disabled.
One worker polls all configured Arr instances immediately at startup, then every
`webhook.queue.poll_interval` seconds (default 60). Both features use the same complete
queue read; notification checks make no additional Arr requests.

Notifications require the existing top-level `pushover` settings (`api_key`, `user_key`,
and `devices`); missing settings fail startup when notifications are enabled. The title
identifies `radarr`, `radarr4k`, `sonarr`, or `sonarr4k`. The body includes the release
and Arr's rejection reasons, and a clickable supplementary URL opens that instance's
`/activity/queue` page, preserving any configured URL base path. Long bodies are
truncated to Pushover's 1,024-character limit. Use dashboard URLs reachable from your
notification devices.

Cleanup runs first. Items it resolves do not notify and their notification tracking is
cleared. Items skipped by cleanup or left unresolved after cleanup errors can still
notify. The worker remembers timers and successful sends in memory per instance and
queue-item ID. When pending alerts are enabled, an item can move between pending and
blocked without sending another alert. A successful scan showing the item absent or
outside the monitored states resets this deduplication; leaving `importPending` also
resets the pending timer. Failed scans do not reset either and elapsed time still
counts, but the worker must see the item pending again before it can alert. A webhook
restart clears both timers and deduplication.

Failed Pushover sends are retried on subsequent scans while the item remains eligible,
with a 10-second request timeout. A timeout after Pushover accepts a message can cause
a duplicate on retry; exactly-once delivery is not guaranteed.

Environment overrides include `WB_WEBHOOK__QUEUE__POLL_INTERVAL`,
`WB_WEBHOOK__QUEUE__CLEANUP__ENABLED`,
`WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__ENABLED`, and
`WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__IMPORT_PENDING_MINUTES`.

## Autobrr Arr façade

The webhook presents the small part of the Radarr and Sonarr APIs used by Autobrr's
native Arr actions and Lists. This lets Autobrr limit filters to titles monitored by Arr
and record real Arr approvals and rejection reasons instead of treating every generic
Webhook action as approved. It also combines the standard and optional 4K instances.

Create two download clients in Autobrr:

| Type | Host |
| --- | --- |
| Radarr | `http://<webhook-host>:9000/autobrr/radarr` |
| Sonarr | `http://<webhook-host>:9000/autobrr/sonarr` |

The façade does not validate `X-Api-Key`, so the API key field can be empty or an
arbitrary placeholder. If a reverse proxy requires basic authentication, configure it
in Autobrr's download-client settings. The Test button calls the façade's compatible
`system/status` endpoint.

### Lists

In Autobrr, create a Radarr or Sonarr List under **Settings → Lists**, select the façade
download client of the same type, and attach the List to the desired filters. The List
uses these endpoints:

| Type | Endpoint |
| --- | --- |
| Radarr | `GET /autobrr/radarr/api/v3/movie` |
| Sonarr | `GET /autobrr/sonarr/api/v3/series` |

By default, Autobrr writes monitored titles to the filter's **Movies/Shows** field. Turn
on **Match Releases** if the generated title patterns should instead match against the
whole release name. Autobrr's **Include Unmonitored** and **Alternate Titles** options
are also supported. Arr tag filtering is not supported by the façade.

Each List is the union of the standard and optional 4K instance of its type. A refresh
fails if any included instance is unavailable, so Autobrr keeps its last successful
filter contents instead of replacing them with an incomplete title set.

### Release actions

Use the Radarr client as the native action on movie filters and the Sonarr client on TV
filters. Do not configure an external filter or generic Webhook action. Prefer making
the Arr action the filter's only action; if other actions are necessary, put the Arr
action last so a later always-successful action cannot obscure a rejection.

Every configured Arr of the selected type evaluates the release using its own library,
monitoring, quality, custom-format, and upgrade rules. The combined result follows these
rules:

- If any Arr approves the release, Autobrr sees an approval.
- If every Arr rejects it, Autobrr sees one line per instance with that instance's reasons
  grouped into a list.
- If no Arr approves and any request fails, Autobrr sees an action error.

An approval means an Arr accepted the grab; it does not confirm that the download later
completed. Mixed per-instance outcomes remain available in the webhook's structured
logs.

Download and magnet URLs can contain tracker credentials. These endpoints are not
authenticated by the webhook, so keep them on a trusted network or protect them with a
reverse proxy.
