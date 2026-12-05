# Frigate bug fixes

Bugs found in upstream [Frigate](https://github.com/blakeblackshear/frigate) during a review for the Bahadur zone detection work, with fixes and tests. Bahadur uses Frigate's configuration and code, so it probably has the same bugs.

- **Base commit:** `55ef0b3` ("Fix custom classification metrics (#25155)", 2026-12-04)
- **Patches:** [`patches/`](patches), four commits made with `git format-patch`
- **Tests:** 25 new unit tests. Each one fails on the base commit and passes with the patches.

## Apply

```bash
git clone https://github.com/blakeblackshear/frigate.git
cd frigate
git checkout -b bug-fixes 55ef0b3
git am /path/to/claude-me/frigate-bug-fixes/patches/*.patch
python3 -u -m frigate.test
```

## Bugs fixed

### Zones (patch 0001)

| # | Bug | Where | Effect |
|---|-----|-------|--------|
| 1 | Zone inertia never decays | `frigate/track/tracked_object.py` | When the object is outside the zone, the code sets `zone_presence = zone_score - 1`, which is the old value again. The docs say inertia counts consecutive frames, but an object that was in the zone for 3 single frames, with 5 frames outside between each, still entered it. |
| 2 | One speed zone's result is used for the next | `frigate/track/tracked_object.py` | `in_speed_zone` was one flag for all zones in a frame. A 0.37 km/h object entered a zone with `speed_threshold: 1000` because an earlier speed zone with no threshold had set the flag. |
| 3 | Speed reset by a zone the object is not in | `frigate/track/tracked_object.py` | With two speed zones, the zone checked second set `current_estimated_speed = 0` while the object was in the first zone. |
| 4 | Comma-separated `objects` string | `frigate/config/camera/zone.py` | `objects: "car,person"` stayed one string. Startup failed with "Zone … is configured to track **c**", and label checks matched by substring (for example `car` inside `carrot`). |
| 5 | `distances: null` with loitering | `frigate/config/camera/zone.py` | `len(None)` raised a `TypeError` while the config loaded. |
| 6 | Pixel coordinates in list form | `frigate/config/camera/zone.py` | Only the x values were checked to decide whether points were pixels, so a list where every x is 0 or 1 was read as relative coordinates. |

### Events and review items (patch 0002)

| # | Bug | Where | Effect |
|---|-----|-------|--------|
| 7 | Descriptions erased when the event ends | `frigate/events/maintainer.py` | Each tracked object update replaced the whole `Event.data` column. A description saved while the object was still tracked (from `genai.send_triggers.after_significant_updates` or from the API) was erased by the next update. Updates now set only the tracker's own keys with SQLite `json_set`. |
| 8 | Clearing a live sub label causes a crash | `frigate/track/object_processing.py` | `POST /events/<id>/sub_label` with `subLabel: ""` stored `(None, None)` instead of `None`. `latest.jpg?bbox=1` and the debug view then failed with `TypeError: 'NoneType' object is not iterable`, and review items showed the object as "person-verified". |
| 9 | Review "new" message skipped | `frigate/review/maintainer.py` | If the first frame was missing from shared memory, the review item became active but "new" was never published. Anything that waits for "new" missed the alert. |

### Time handling (patch 0003)

| # | Bug | Where | Effect |
|---|-----|-------|--------|
| 10 | Time-of-day filter ignores daylight saving | `frigate/api/event.py` | The `time_range` filter on `/events` and `/events/search` applied today's UTC offset to every event, so events from the other half of the year were off by an hour. Each event now uses the offset in effect when it started. The summary endpoints already did this. |
| 11 | `/timeline/hourly` wrong for half-hour timezones | `frigate/api/app.py` | It floored to the UTC hour and then added the minute offset. In IST (UTC+5:30), an event at 15:40 landed in the 16:00 bucket. This is API-only; the web UI does not call it. |
| 12 | `is_current_hour()` true for any past time | `frigate/util/time.py`, `frigate/api/export.py`, `frigate/record/export.py` | With no lower bound, the "No previews found" export check never ran. Preview exports that ran into the current hour put the newest cached frames before the older preview files. |

### Input checks and latent bugs (patch 0004)

| # | Bug | Where | Effect |
|---|-----|-------|--------|
| 13 | MJPEG stream parameters | `frigate/api/defs/query/media_query_parameters.py` | `?fps=0` divided by zero, and a negative `fps` or `height=0` also broke the stream. Both must now be at least 1. |
| 14 | Hailo `output_type` loop | `frigate/detectors/plugins/hailo.py` | The loop variable overwrote the dict it was iterating. No current caller passes `output_type`, so this does not happen yet. |
| 15 | `deep_merge` drops `merge_lists` | `frigate/util/builtin.py` | Nested lists were not merged. No current caller passes `merge_lists=True`, so this does not happen yet. |

## Choices worth a second look

- **Inertia (bug 1):** while the object is outside the zone, presence goes down by 1 each frame instead of resetting to 0. This matches what the original `zone_score - 1` appears to intend, and one jittery frame does not undo progress. If you want strictly consecutive frames as the docs say, set presence to 0 instead. Once inertia is met, presence still never drops, as before.
- **Review "new" (bug 9):** the "new" message is now sent even if there is no thumbnail yet. The thumbnail is written on the next update, so a notification sent on "new" can briefly link to an image that does not exist yet.
- **Preview export (bug 12):** a preview export of a past range with no preview files now returns "No previews found for time range" instead of starting an export that has nothing to read.

## Test results

The full suite was run outside Docker on Python 3.13, with the `/labelmap.txt` path redirected to the repo copy. The same 21 tests fail with and without the patches. Those tests need packages or hardware this environment does not have (sqlite-vec, RKNN, Axelera, a worker process start that times out).

| | Tests run | Failed |
|-|-----------|--------|
| Base commit | 2393 | 21 (environment) |
| With patches | 2418 | the same 21 |

## Sending these upstream

Frigate's [`AI_POLICY.md`](https://github.com/blakeblackshear/frigate/blob/dev/AI_POLICY.md) requires a person to read and submit every pull request, write the description in their own words, and disclose how AI was used. Its [`CONTRIBUTING.md`](https://github.com/blakeblackshear/frigate/blob/dev/CONTRIBUTING.md) asks for a discussion before large changes. These patches are a starting point for that. Smaller pull requests (for example one per patch) will be easier to review.
