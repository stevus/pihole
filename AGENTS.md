# Personal Pi-hole blocklists

## Intended workflow

This repository maintains personal DNS blocklists for Pi-hole. When the user
asks to add a list, block a domain, or expand blocking, assume the result must
be consumable by the repository's `rebuild.py` workflow on the Pi-hole host.

- Prefer adding confirmed domains to an existing hosts-format source list.
- Any new Pi-hole source list must also be added to `rebuild-lists.txt` in the
  same change. Update `build.py` source selection if the new list belongs in
  the generated `strict.txt` aggregate. Do not leave an unselected list and
  describe it as ready for the normal rebuild workflow.
- Validate with `python3 build.py --check` and `python3 rebuild.py` (preview).
  Regenerate `strict.txt` with `python3 build.py` after source-list edits.
- Read the current README, rebuild configuration, and implementation before
  making claims about what publishing or rebuilding applies. The current
  rebuild creates snapshots and assigns lists to the enabled `Filtered` group.
- Repository edits, a commit, a preview, and a successful live rebuild are
  distinct outcomes. Report which actually happened. Do not claim that a
  live Pi-hole changed without evidence. Running the destructive `--apply`
  workflow requires live-application scope from the user; ordinary list edits
  do not imply clearing live subscriptions and allow/deny rules.

## DNS limits and browser filters

Pi-hole blocks hostnames, not URL paths or HTML elements. Empty ad placeholders
can remain after ad requests are blocked. Shared hosts may serve essential
content alongside advertising.

- Do not present cosmetic CSS or browser-only URL rules as a Pi-hole fix.
- Do not introduce or expand a browser-only list as fulfillment of a Pi-hole
  request without first explaining the limitation and obtaining explicit scope
  for a separate browser-blocker workflow.
- The existing `browser-filters.txt` is a legacy, separate browser artifact.
  `rebuild.py` does not install it. Never add it to `rebuild-lists.txt` or convert
  its path rules into blanket shared-host blocks just to make them load.
- If the desired result cannot be achieved safely with DNS blocking, state
  that clearly. Preserve essential content, login, media and consent services.

## Investigate before explaining

When the user reports ads or says lists were published, inspect fresh evidence
before diagnosing. Do not assume publication failed or that new ads use the
same domains. Treat the user's report of applying the lists as established.

- Capture current network attempts, successful responses, failures, and page
  appearance. Distinguish loaded ads, empty placeholders, and editorial content.
- Compare observed hosts with the actual selected lists. Check live DNS or
  Pi-hole state when accessible; distinguish system cache results from direct
  resolver answers. Do not assert a cache or group issue from conjecture.
- Distinguish an isolated browser simulation from the user's real browser and
  live DNS behavior. Timing correlations alone do not prove script causation.
- Record additions, evidence, uncertain classifications, and verification in
  `notes.txt` and/or `audits/`. Keep cookies, tokens, full query strings, and
  personal identifiers out of the repository.
- Preserve unrelated work and report what remains unverified. Do not claim all
  ads are blocked based on one visit or a partial smoke check.
