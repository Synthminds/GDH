# Refinement log: find-assets

Format: `YYYY-MM-DD | observation | change | files`

2026-11-23 | skill authored | first version | SKILL.md, references/, scripts/assets.py
2026-11-23 | review: the fonts group stopped at a classification and offered only the overused interface faces, so agents fell back on defaults | added a shortlist of open-license faces for each classification (labelled UNTESTED, license pages not read) and an overused-in-generated-work list that needs a reason from the brief; tool pick points to kernel rule 8 | SKILL.md, references/group-fonts.md
2026-11-23 | review: a brief pointer named design-brief; the overused list differed from the tell scan | no confirmed brief starts align; Manrope and Plus Jakarta Sans added; list mapped to the tell codes; one Defaults lead-in; short description sentences | SKILL.md, references/group-fonts.md
2026-12-22 | the owner's library was searched only when already connected, so most sessions skipped it | tier 2 is the default source; library.py reaches a local checkout through its own read-only server | SKILL.md, references/search-order.md, scripts/library.py
