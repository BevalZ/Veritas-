# ClipFerry visual language research

## Sources

* NextStar Systems Clipferry page, https://nextstarsystems.com/clipferry/
* ClipFerry transfer tool page, https://clipferry.com/

## Findings

The NextStar Systems product describes a card layout with glass cards, colored
folders, search and local privacy. Its public copy emphasizes showing context
for each card, choosing transparency levels, and keeping data on the user's
devices. Those ideas map cleanly to the existing Web Runner, where each run is
already a context-rich artifact card and configuration is local.

The clipferry.com product is a separate private transfer tool with a darker,
nautical interaction model. Its visual metaphors would require a larger
information-architecture change and do not map directly to the current audit
workbench.

## Recommendation

Use the clipboard-product reference for the first Web Runner shell pass. Keep
this pass restrained by using local CSS tokens, rounded cards, subtle glass
surfaces, colored status accents, and an explicit local/private status. Avoid
remote assets, new dependencies, or a full report redesign.
