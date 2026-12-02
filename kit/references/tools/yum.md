# yum

Catalog entry: [yum.json](../../catalogs/tools/yum.json). Source: https://yum.design

Terms in this card. A screen is one screenshot of a website section, landing page or app screen, with notes on its palette, type, layout and mood. Some screens carry a short motion clip. A collection is a saved group of screens.

## What it makes

- Reference screens from shipped websites and apps, found by plain-language description.
- Notes for each screen: exact colors, typefaces with sizes, layout, mood, and for some a motion recording.
- Similar screens from one chosen screen.
- It makes no design, no code and no asset you may store or ship. The screens belong to their owners.

## Connection and auth

- Remote MCP server over HTTP. The user signs in through the browser from the host's MCP menu. No key and no header.
- The agent cannot sign in for the user.
- On 2026-12-02 the publisher's connect page said the server was not open yet. Check presence before you plan around it.

## Cost model

- Plan-based. The free plan allows a small number of searches a day, shared between the site and the agent. Pro removes the cap.
- Read current limits on the publisher's site; do not store them.
- Each search uses the daily quota. No call spends money directly.

## Call order

1. Confirm the server is present in this session.
2. Call `search_screens` with a plain description of the screen you need.
3. Call `get_screen` on the closest results for palette, type, layout and motion notes.
4. Call `more_like_this` from the best screen to widen the set.
5. Write down what to take as principles: grouping, spacing, hierarchy, motion timing. Do not copy the screen.

## Key tools

Names from the publisher's setup prompt; the live tool list was not read.

| Tool | Use it when | Access and side effects |
|---|---|---|
| `search_screens` | You need real examples of a screen type | Read, uses the daily quota |
| `get_screen` | You need one screen's palette, type and motion notes | Read |
| `more_like_this` | You found a good example and want neighbours | Read |
| `list_collections`, `get_collection` | The user saved collections on the site | Read |

## Inputs

- A plain-language description of a screen, for example "pricing page with a yearly toggle".
- A screen id from results. No uploads.

## Outputs and how to bring them into a project

- Notes and links only. Use them in the brief, the mood board or the reverse-engineering notes.
- Do not download screenshots into the project or into the owner's asset library. The publisher's terms allow reference and study only and forbid copying or redistributing library material.
- Cite the screen by product name and link when it informs a decision.

## Handoffs

- reverse-engineer: pass the chosen live product URL to [REA](rea.md) when you need to study the real page.
- moodboard: describe the reference in words and link it. Do not embed the image.
- The originality gate checks that the result does not copy a reference.

## Limits and failure modes

1. The server may not be open. A missing server means fall back to a manual web search for references.
2. The daily search quota on the free plan runs out quickly. Plan searches; do not loop.
3. Product names and logos in screens are trademarks of their owners.
4. Notes on fonts are approximate when a screen uses a custom typeface.

## Best for

- Finding how shipped products solve a screen type before you design it.
- Collecting palette, type and motion facts as reference for a brief.

## Wrong for

- Assets to store or ship: use the asset catalog and the asset library.
- Studying one live page in depth: use [REA](rea.md).

## Evidence

- DOCUMENTED on 2026-12-02 from the publisher's home, connect and copyright pages.
- Not run: the server was absent from the session and marked not open. No tools/list and no call ran.
- Weakest claim: the tool names, taken from the publisher's setup prompt.
