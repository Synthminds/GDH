# Forever Components

Catalog entry: [forever-components.json](../../catalogs/tools/forever-components.json). Source: https://forevercomponents.com/connect/

Terms in this card. A component is one animated web design in a single source file. A copy is one `get_component_code` call that returns source. A free component is in the public library; a Pro pack component is sold separately.

## What it makes

- Candidates for animated interface sections: pricing tables, loaders, heroes, cards, backgrounds and similar.
- The full single-file source of one chosen component.
- Motion facts for a component, including its reduced-motion support.
- The licence text and the notice that must stay with a copy.
- It makes no new design, no image, no video and no deployment. It returns existing library items only.

## Connection and auth

- Remote MCP server. Two routes: sign-in (the address ending `/mcp/connect`, no key) or a key sent as `Authorization: Bearer` to the address ending `/mcp`.
- Prefer sign-in. The user adds the connector and chooses Allow. The agent cannot do this step.
- A key is a password. Never ask for it in chat and never write it into a file. The user makes and replaces it on the account page.
- Search and detail calls work without an account. Code copies need an account.

## Cost model

- Free: `search_components`, `get_component`, `list_categories`, `get_license`, `get_motion_info`.
- Metered: `get_component_code`. Each new design copied uses one copy from a daily quota. Copying the same design again is free. Copies made on the website share the same count.
- Members get a larger quota. Read the current limits on the publisher's connect page; do not store them.
- GATE: get the user's yes before each `get_component_code`.

## Call order

1. Call `list_categories` to read the categories, roles and styles you can filter by.
2. Call `search_components` with the user's words and filters.
3. Shortlist from metadata only. Call `get_component` for details and `get_motion_info` for motion and reduced-motion support.
4. Call `get_license` once per session. Note whether the chosen item is free (MIT) or Pro.
5. GATE: call `get_component_code` only for the chosen item, with the user's yes.
6. Keep the notice at the top of the file. Adapt the code to the project's tokens.

## Key tools

| Tool | Use it when | Access and side effects |
|---|---|---|
| `list_categories` | You need the filter vocabulary | Read, free |
| `search_components` | You need candidates by words, category, role, labels or motion level | Read, free |
| `get_component` | You compare a shortlist; no code returned | Read, free |
| `get_motion_info` | You check motion and reduced-motion support | Read, free |
| `get_license` | You need the licence and the notice to keep | Read, free |
| `get_component_code` | One chosen item needs its source | Read, uses one copy from the daily quota |

## Inputs

- Plain-language search words, plus optional category, role, label and motion-level filters.
- A component id from search results. No uploads.

## Outputs and how to bring them into a project

- Source arrives as text in the tool result. Save it into the project at once.
- Keep the SPDX line and source comment at the top of a free component. They carry the MIT notice.
- Record the item in the project's asset manifest with its source, licence and date.
- A Pro pack component may be used in a personal or client project, but its source files must not be shared or resold on their own. Never commit Pro source to a public repository.

## Handoffs

- ui-components: when the item needs restyling, move it into the project's own primitives and tokens.
- motion: check the reduced-motion path with the motion skill before handoff to code.
- asset-library: a free component may be stored in the owner's asset library with its notice. A Pro component may not.

## Limits and failure modes

1. A code copy without sign-in or key fails with `FORBIDDEN_KEYLESS_CODE`.
2. An invalid or replaced key fails with `AUTH_REQUIRED`. The user makes a new key.
3. `COPY_QUOTA_EXCEEDED`: the daily copies are used. Searching still works. Do not retry until the reset.
4. `RATE_LIMITED`: wait a minute, then ask once.
5. `DAILY_LIMIT`: the daily call limit is reached. Stop and tell the user.
6. Animated components can be heavy. Check performance and reduced motion before shipping.

## Best for

- An animated section (pricing, loader, hero) where a ready motion idea saves time.
- Comparing several motion treatments before choosing one.
- Feeding free, MIT components into the owner's asset library with their notices.

## Wrong for

- A static component set in the project's design system: use [21st.dev](21st-dev.md) or the project's own primitives.
- Original motion design: build it with the motion skill.

## Evidence

- DOCUMENTED on 2026-12-02 from the publisher's connect, licence and help pages.
- Not run: the connector was absent from the session. No tools/list, no search and no copy ran.
- Weakest claim: the tool names and error codes, which come from the connect page and not from a live tools/list.
