# Personal Pi-hole blocklists

Manually curated blocklists to refine over time from sites I visit. Entries come from browsing audits; they are a starting point, not comprehensive coverage of the web. Per-host observations and decisions are recorded in `audits/`, with maintenance summaries in `notes.txt`.

## Lists

| File | Purpose | Edit directly? |
| --- | --- | --- |
| [ads-trackers.txt](ads-trackers.txt) | Ads, analytics, advertising identity matching, marketing SDKs, and suspected tracking | Yes |
| [optional-services.txt](optional-services.txt) | Services I may choose to block: comments, remote fonts, newsletters, consent tools, and bot protection | Yes |
| [strict.txt](strict.txt) | Combined version of both Pi-hole lists | No; generated |
| [browser-filters.txt](browser-filters.txt) | Browser-only cosmetic cleanup and path-specific request rules | Yes |

Subscribe to `ads-trackers.txt` for the baseline. Subscribe to `strict.txt` if you also want to block optional services. Alternatively, subscribe to the two editable lists separately to control their Pi-hole group assignments independently. Subscribing to all three is unnecessary.

Each entry uses hosts format: `0.0.0.0 hostname`. This blocks that exact hostname across all sites for assigned clients. It does not block every subdomain, or distinguish URL paths on a shared host.

## Fine-tune after browsing

1. Inspect browser network requests and the Pi-hole query log. A third-party request alone does not establish that a host is a tracker.
2. Add an identified advertising or tracking hostname under an appropriate category in `ads-trackers.txt`. Put functional services you deliberately want blocked in `optional-services.txt`.
3. Record useful evidence, uncertain classifications, and breakage in `notes.txt`. Avoid storing full query strings, cookies, or personal identifiers.
4. To stop blocking a hostname from these lists, remove its line or comment it out with `#`. If another subscribed list also blocks it, removing it here will not unblock it; use a Pi-hole allow rule for the intended clients if needed.
5. Run `python3 build.py` to validate the source lists and regenerate `strict.txt`. It rejects malformed entries and duplicates within or across lists. Run `python3 build.py --check` to verify without writing.
6. Publish the updated files, update Gravity, and revisit affected sites. Review the query log and test any functions that stopped working.
7. Keep reviewed changes in Git so additions and removals can be traced and reverted.

## Hosting and Pi-hole setup

### Clear and rebuild from local files (Pi-hole v6)

Use `rebuild.py` on the Pi-hole host for a full replacement workflow. No hosting
is required. Edit `rebuild-lists.txt` to choose local hosts files; it currently
selects both `ads-trackers.txt` and `optional-services.txt` (338 hosts, including
the optional service blocks). Paths are relative to the configuration file.

```sh
# Preview and validate; works on your laptop too.
python3 rebuild.py

# On the Pi-hole host, from a copy of this repository:
sudo python3 rebuild.py --apply
```

Every application backs up the active gravity SQLite database, deletes **all
subscriptions and manual exact/regex allow/deny rules**, and inserts fresh
subscriptions to snapshots of your chosen local files. It then runs
`pihole -g -f`, checks that Gravity contains the expected domains for every
list, and runs `pihole reloadlists`. No merge or incremental list edit occurs.
Clients and groups remain; all new lists use only the **Filtered group**, looked
up by name. This group must already exist and be enabled; otherwise the script
stops before clearing any lists. Automatic Default group assignments are removed.
Clients assigned exclusively to other groups will need their assignments changed
if they should use these lists.

Requires Python 3 and Pi-hole v6 with `pihole` and `pihole-FTL` on PATH. The
script reads the active database location using `pihole-FTL --config files.gravity`.
Do not run it concurrently with another rebuild, Gravity update, or web UI list
edit. The selected files are validated before any changes. SQL deletion and
insertion are one transaction; the subsequent CLI rebuild is a separate step.

Backups (`list-backup-*/gravity.db`) and readable source snapshots (`local-lists-*`)
are kept beside the active database. Snapshots stay available for scheduled
Gravity runs; edit the repo files and rerun this script to change their contents.
Old backup/snapshot directories are retained deliberately; remove old ones only
after confirming no active subscription or backup you need references them.
If the CLI fails, the script exits unsuccessfully and prints the original backup
path. Fix the problem and rerun, or stop FTL and restore that backup before
restarting FTL. It does not automatically roll back a failed CLI rebuild.

Implementation references: [Pi-hole database documentation](https://docs.pi-hole.net/database/domain-database/)
and [Gravity implementation](https://github.com/pi-hole/pi-hole/blob/master/gravity.sh).

### Hosted subscriptions

Serve the selected `.txt` files at stable HTTP(S) URLs reachable by Pi-hole. URLs must return raw text rather than a repository preview or login page. Add the URL to Pi-hole's blocking lists, enable it for the intended client group, then update Gravity in the web interface or with `pihole -g` on the Pi-hole host.

Example URL: `https://YOUR-HOST/blocklists/ads-trackers.txt` (replace with your real hosting address).

The previous `comicbook-*.txt` names have been replaced. Update any existing subscriptions to the new URLs when publishing this version.

## Browser filtering for placeholders and shared hosts

`browser-filters.txt` is a separate browser subscription. It is not included in
`strict.txt`, `rebuild-lists.txt`, or the Pi-hole rebuild. Pi-hole cannot hide HTML
elements or block one URL path while allowing other paths on the same hostname.

Import the file's rules into a browser blocker that supports custom Adblock-style
filters (for example, uBlock Origin's My filters), or host the raw file and add its
URL as a custom filter-list subscription. Apply/update the browser filters and
reload the page. Browser installation is separate from the Pi-hole setup.

The initial rules hide Yahoo's top banner and observed ad containers, and block
specific advertising/analytics paths on its shared CDN. They preserve the Yahoo
homepage wrapper, normal CDN images/fonts, and video-player scripts. Rules are
scoped to `www.yahoo.com`; they do not blanket-block those shared hosts.

For future audits: confirm an element's purpose and whether it is present in the
original HTML before attributing it to a nearby network request. Prefer stable,
site-scoped CSS classes over positional XPath selectors. For shared hosts, add
path-specific browser rules supported by observed requests; for dedicated ad or
tracking hosts, use the Pi-hole lists. Keep uncertain endpoints under review.

Syntax reference: [uBlock Origin static filter documentation](https://github.com/gorhill/uBlock/wiki/Static-filter-syntax).

## Current review notes

- Shared marketing hosts such as `connect.facebook.net` and `www.redditstatic.com` can also support legitimate features.
- `trx-hub.com` remains a suspected tracking pixel; ownership was not verified.
- Optional services can affect page layout, comments, signup, consent controls, or access checks. Their presence in a list is a personal blocking choice, not an assertion that they are all trackers.
- These lists are maintained manually. Additional visits, consent choices, and ad auctions may reveal new hosts.
- File validation does not verify live Pi-hole behavior. This repository does not configure hosting or a running Pi-hole automatically.
