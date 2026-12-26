---
name: design-md-writer
description: >
  Generates or updates a getdesign.md-style DESIGN.md design system document
  (Google DESIGN.md alpha format) for a company, product, or project. Use this
  skill whenever the user asks to create, write, or update a DESIGN.md, design
  system, visual language guide, style guide, or design tokens file — even if
  they just say "write me a design doc" or "define the styles for this app".
  Also use it when the user describes a visual direction (e.g. "Apple-inspired",
  "minimal and dark", "bold and editorial") or wants a design reference in the
  style of an existing brand. Do not wait for the user to use the exact word
  "DESIGN.md".
---

# DESIGN.md Writer

Produces a single-file `DESIGN.md` in the **getdesign.md registry style**: YAML
front-matter tokens (`colors`, `typography`, `rounded`, `spacing`, `motion`,
`components`) followed by human-readable rationale sections in the canonical
DESIGN.md section order. The output should be readable by both people and
coding agents, and should follow the format rules in this skill.

## Phase 1 — Intake (do not write until this is settled)

**Always use the `question` tool for questions.** Every question to the user —
project identity, design direction, theme mode, missing inputs — must be asked
through the `question` tool, not as plain chat text. One `question` call may
contain multiple related questions/options; wait for the answers before moving
on. Never write the DESIGN.md before the required answers are in.

### 1. Identify the company or project first

Before suggesting any styles, ask which company, product, or project the
DESIGN.md is for. Use the `question` tool for this first.

- Do not silently invent a brand or assume a name from a folder.
- If a name is only inferable from the repo, confirm it.
- Ask for the company/product/project name and, if unclear, one line on what it
  does and who uses it.
- Do not offer design directions in this step.
- Skip this step only if the user already explicitly named the company,
  product, or project in the conversation.

### 2. Establish the visual direction — offer choices if missing

Only after the company/product/project is known: if the user has **not
specified a design direction**, use the `question` tool to propose 3–5 concrete
directions made specifically for that project. Base them on what the project
does, who uses it, its domain, and any context or assets already provided. Do
not use a fixed menu of generic styles, and do not pick one silently.

Each direction should include:
- a short name
- one-sentence mood / positioning
- canvas, ink, and accent direction
- type feel (display + body)
- shape/radius and surface character
- why it fits this specific project

Always include an "Other / describe my own" choice in the `question` call,
along with a way to mix options or name a reference brand.

If the user named a reference brand or direction, that counts as specified.
Do not offer directions again unless the direction is genuinely ambiguous.

### 3. Ask about light/dark theme mode and remaining inputs

Use the `question` tool again for this phase. Ask about theme mode with
concrete options:

- **Light only**
- **Dark only**
- **Both — light and dark themes** (do you want a system-preference default,
  with separate palettes for each?)
- **Other / custom** (e.g. a dark marketing site with a light app shell, or
  brand-coloured themes)

Then collect anything still missing in the same `question` call where
practical, not a drip of follow-ups:

| Input | Why it matters |
|---|---|
| **Product type** | Marketing site, dashboard, mobile app, docs, commerce, internal tool… |
| **Audience** | Who uses it and in what context |
| **Existing brand assets** | Logo, palette, fonts, product screenshots, tone |
| **Existing styles** | Any CSS/theme already present — describe it, don't contradict it |
| **Language(s)** | UI language and any typographic conventions |
| **Responsive target** | Mobile-first or desktop-first; breakpoints that matter |
| **Accessibility intent** | Confirm if unstated: WCAG AA obligation, AAA, best-effort AA, or design-first with noted gaps |
| **Motion** | Static/restrained, subtle feedback, or expressive motion |
| **Output path** | Default: `DESIGN.md` at the project root |

Never infer accessibility intent if the user has not addressed it — ask as part
of this intake. If they decline to specify, state the assumption in **Known
Gaps**.

If the user chooses both themes, define shared brand roles at the top level of
`colors` and nest mode-specific surfaces/text under `light:` and `dark:` groups
in the YAML (referenced as `{colors.light.surface}` / `{colors.dark.surface}`),
and document both palettes in the **Colors** section with their contrast
decisions. If only one mode, state that explicitly in the Overview/Colors and
list the unbuilt mode as a **Known Gaps** item if relevant.

### 5. Reference research (optional)

If the user asks for a specific brand analysis or reference (e.g. "Stripe-like"
or "analyse Figma"), you may use web search/fetch tools when available to check
the getdesign.md registry, the official DESIGN.md spec, or existing registry
entries for that brand. Work from what you find plus the user's brief and
assets; if the network is unavailable, proceed from the user's brief and
general design knowledge.

Use references for **principles only** — never copy another product's design
system or brand assets verbatim, and do not claim the result is an official
brand system. Adapt values to the user's project.

## Phase 2 — Write the DESIGN.md

### Canonical section order

Use `##` headings. Required sections present in the file must appear in this
order (spec aliases in parentheses). Omit a section only when it genuinely does
not apply; never pad it with generic filler.

1. **Overview** (Brand & Style)
2. **Colors**
3. **Typography**
4. **Layout** (Layout & Spacing)
5. **Elevation & Depth** (Elevation)
6. **Shapes**
7. **Motion & Micro-interaction** (Motion & Micro-interactions, Motion)
8. **Voice & Content Strategy**
9. **Components**
10. **Do's and Don'ts**

Then include the registry's closing analysis sections when useful:

11. **Responsive Behavior**
12. **Iteration Guide**
13. **Known Gaps**

An optional `#` title before `##` headings is fine. Keep required section
headings in the canonical spelling (`Colors`, `Do's and Don'ts`) even if your
prose uses UK English.

### YAML front matter (always include)

Start the file with `---` fences containing the token system. Use quoted values
where YAML could misparse.

```yaml
---
version: alpha
name: <Company-or-Project>-design-plan
description: >
  One dense paragraph: visual direction, audience, canvas and ink tones, primary
  accent, type stack, layout/spacing approach, decorative system, and what the
  design is explicitly not.

colors:
  primary: "#1a1c1e"
  on-primary: "#ffffff"
  ink: "#1a1c1e"
  body: "#4d4d4d"
  muted: "#8f8f8f"
  hairline: "#ebebeb"
  canvas: "#fafafa"
  surface: "#ffffff"
  error: "#b42318"

typography:
  display-lg:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: 48px
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: -0.02em
  body-md:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: 0px
  code:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: 0px

rounded:
  none: 0px
  sm: 6px
  md: 8px
  lg: 12px
  full: 9999px

spacing:
  xxs: 4px
  xs: 8px
  sm: 12px
  md: 16px
  lg: 24px
  xl: 32px
  section: 96px

motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 240ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)

components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm} {spacing.lg}"
    height: 40px
  button-primary-active:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.md}"
  text-input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
    padding: 10px 14px
    height: 40px
  feature-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body-md}"
    rounded: "{rounded.lg}"
    padding: "{spacing.xl}"
---
```

#### Front-matter rules

- `version: alpha` — current format version.
- `name` — kebab-case project identifier or `<Brand> analysis`.
- `description` — always use a folded block (`>`) or double quotes. Never a bare
  scalar containing `: `; that causes a YAML parse error. No backticks in YAML.
- `colors` — flat `token-name: "#hex"` entries. Define `primary` and
  `on-primary`, plus surface, text, border/hairline, and semantic roles as
  needed. For adaptive light/dark themes, keep shared brand roles at top level
  and nest surfaces under `light:` / `dark:` groups (spec supports grouped
  tokens; then reference `{colors.light.surface}`).
- `typography` — each token is an object with `fontFamily`, `fontSize`,
  `fontWeight`, `lineHeight`, `letterSpacing` (optional `fontFeature`,
  `fontVariation`). Sizes use `px`, `rem`, or `em`. Line height may be a
  unitless ratio or a dimension. Omit `letterSpacing` when zero or write `0px`.
  Use a consistent naming family (`display-*`, `heading-*`, `body-*`,
  `label-*`, `code`, `button*`).
- `rounded` — corner-radius scale in `px`, e.g. `none`, `sm`, `md`, `lg`, `xl`,
  `pill`, `full`. Do not call this key `borderRadius`; the spec key is
  `rounded`.
- `spacing` — base unit plus complete scale with no gaps. Name semantic steps
  where useful (`section`, `gutter`).
- `motion` — optional purpose-named entries with `duration` (`ms`), `delay`
  (`ms`), `timingFunction`. Use semantic names like `state-change`,
  `surface-enter`, `surface-exit`, not raw speed names.
- `omitted` — optional list of token groups intentionally absent. Use when a
  group is deliberately out of scope, e.g.
  `omitted: [{section: motion, reason: "No motion beyond native browser feedback"}]`.
- `components` — component keys map to property groups. Spec-defined properties:
  `backgroundColor`, `textColor`, `typography`, `rounded`, `padding`, `size`,
  `height`, `width`. Quote all token references: `"{colors.canvas}"`,
  `"{typography.body-md}"`, `"{rounded.lg}"`, `"{spacing.md}"`. Never inline a
  hex value in a component when a color token exists. Registry files sometimes
  use `borderColor`; it is accepted by consumers with a warning, so prefer the
  spec properties in YAML and describe borders/shadows in prose unless the
  extra key is essential.
- Variants are **separate component entries**, not pseudo-selectors:
  `button-primary`, `button-primary-hover`, `button-primary-active`,
  `button-primary-disabled`, `text-input-focused`, `pricing-card-featured`,
  `category-tab-selected`. Each entry restates the relevant tokens so it can be
  read independently.
- Every defined color token should be referenced somewhere in the system. If a
  token exists only for illustration or a rare state, still reference it in a
  component entry or prose.
- Define each top-level key once. Do not duplicate token blocks between front
  matter and fenced YAML in the body.

### Body sections

Write each section with concrete values and inline token references in
backticks. Do not use vague adjectives without a value backing them.

#### Overview

One or two paragraphs describing the design philosophy, audience, emotional
response, strongest visual metaphor, and what the system is **not**. Reference
tokens in prose. End with a **Key Characteristics:** bullet list (6–10 bullets)
that summarises the canvas, ink, accent strategy, type pairing, surface rhythm,
shape language, and decorative rules.

#### Colors

Open with a short paragraph on the palette strategy. Then group bullets under
subsections:

- `### Brand & Accent`
- `### Surface`
- `### Text`
- `### Borders`
- `### Semantic`

Bullet format: `- **Token Name** (\`{colors.token}\` — #hex): where and why it
is used.` Cover every colour in the front matter. Include hover/active/disabled
tints, subtle surface steps, and gradient stops if the system uses them.
Mention sources/screens if the document is an analysis.

#### Typography

- `### Font Family` — each family, its role, and its fallback stack.
- `### Hierarchy` — Markdown table:
  `| Token | Size | Weight | Line Height | Letter Spacing | Use |`
  Include every typography token. Reference token paths in backticks.
- `### Principles` — bullets covering display tracking, weight ladder, when
  mono/serif/sans is used, and any non-negotiable typographic rule.
- `### Note on Font Substitutes` — if a font is licensed, proprietary, or
  unlikely to be installed, name the closest free substitute and what to
  preserve (weight, tracking, proportions). Prefer system stacks unless a
  brand font is specified.

If the UI is not English, capture language-specific conventions here.

#### Layout

- `### Spacing System` — base unit, full token scale with values, card
  interior padding, button padding, section rhythm.
- `### Grid & Container` — max content width, grid columns, common layouts
  (hero split, feature grids, pricing grids), alignment.
- `### Whitespace Philosophy` — how whitespace creates rhythm, separation, and
  hierarchy.

#### Elevation & Depth

A table: `| Level | Treatment | Use |` covering flat/hairline, card lift,
floating surfaces, focus rings, etc. Then `### Decorative Depth` describing
gradients, illustration, product screenshots, patterns, and what is forbidden.

#### Shapes

- `### Border Radius Scale` — table: `| Token | Value | Use |` listing every
  `rounded` token.
- `### Photography & Illustration Geometry` — image treatment, avatar shape,
  logo rules, screenshot framing, etc. (or note if the product has no imagery).

#### Motion & Micro-interaction

State what moves, what does not, duration/easing rules, and reduced-motion
behaviour. If motion tokens exist, reference them. If the direction is
deliberately static, say so explicitly and avoid fake motion tokens.

#### Voice & Content Strategy

Bullets for: tone of voice, capitalisation, canonical terminology and terms to
avoid, button/action label grammar, empty/loading/error copy, and
dates/numbers/units.

#### Components

Group components into `###` subsections such as Navigation, Buttons, Cards &
Containers, Inputs & Forms, Bands, Data Display, Overlays, Footer. For each
component:

```markdown
**`button-primary`** — the primary action across marketing and app surfaces.
- Background `{colors.primary}`, text `{colors.on-primary}`, type
  `{typography.label-sm}`, rounded `{rounded.md}`, padding
  `{spacing.sm} {spacing.lg}`, height 40px.
- Active state lives in `button-primary-active`; disabled state lives in
  `button-primary-disabled`.
```

Cover every component key in front matter plus any important component detail
that is prose-only. Specify all relevant states (default, hover where useful,
active/pressed, focus, disabled, error/selected/featured). Be concrete
(`padding: 10px 14px`, `rounded: 8px`) — never "slightly rounded" or "subtle
shadow". Reference component tokens as `{components.button-primary}` in prose
when pointing to another style.

#### Do's and Don'ts

Two subsections, `### Do` and `### Don't`, with specific, token-referenced
guardrails. Include accessibility expectations derived from the stated intent
(e.g. contrast targets, focus visibility, touch targets). State what the
design is not and common misuses to avoid.

#### Responsive Behavior (registry extra)

- `### Breakpoints` — table: `| Name | Width | Key Changes |`.
- `### Touch Targets` — minimum 44×44px for touch controls; note any deliberate
  exceptions.
- `### Collapsing Strategy` — how nav, grids, hero, pricing, and complex
  cards reflow at each breakpoint. Specify column counts, gaps, and stacking
  order, not just "stacks on mobile".
- `### Image Behavior` — cropping, scaling, scrolling, and fallback rules.

#### Iteration Guide (registry extra)

Numbered rules for agents extending the file: focus on one component at a time,
reference components by YAML key, add variants as separate entries, keep token
refs, preserve the stated aesthetic rules, and re-check token references and
section order after edits.

#### Known Gaps (registry extra)

Honest bullets on missing information: proprietary fonts and substitutes,
unverified hover/error states, animations out of scope, product surfaces not
analysed, assumptions made because the user did not specify accessibility or
theme details, and anything not observable in the supplied material.

## Writing rules

- Every visual claim is backed by a token, a value, or a concrete rule.
- Use token references (`{colors.primary}`, `{typography.body-md}`,
  `{rounded.md}`, `{spacing.lg}`, `{components.button-primary}`) consistently
  between YAML and prose.
- Derive radius, weight, motion, and decoration from the chosen direction.
  Do not add gradients, shadows, or a second accent family unless the
  direction calls for them.
- Do not copy another product's DESIGN.md or brand assets verbatim. If asked to
  analyse a brand, produce an original, clearly adapted analysis and note the
  independence in Known Gaps.
- Do not define tokens or components the project will never use.
- Do not use bare hex values in component entries when a colour token exists.
- Keep YAML keys and required section headings in canonical spelling
  (`colors`, `rounded`, `Colors`, `Do's and Don'ts`).
- Aim for a complete, focused document; registry analyses typically run a few
  hundred lines. Prioritise usefulness over padding.

## Phase 3 — Validate and deliver

1. Write the file to the requested path (default `DESIGN.md` at the project
   root) using the write tool.
2. Validate the structure before handing it back:
   - Resolve every `{token.path}` reference; no broken references.
   - Confirm `primary` exists in `colors` and every colour token is used.
   - Check component `backgroundColor`/`textColor` pairs against the project's
     accessibility intent (WCAG AA normal text requires 4.5:1).
   - Check that typography, spacing, and rounded scales are present and named
     consistently.
   - Confirm the front matter parses as YAML and the `##` headings follow the
     canonical order.

3. Self-check before finishing:
   - [ ] Company/project was confirmed first, before any visual directions were
         proposed; all intake questions went through the `question` tool.
   - [ ] Visual direction was confirmed (or the chosen direction is stated and
         agreed).
   - [ ] Light/dark theme mode was explicitly confirmed with the user, and both
         palettes are documented if both modes were chosen.
   - [ ] Front matter is valid YAML and `description` is quoted or a `>` block
         scalar with no backticks or unquoted `: `.
   - [ ] Canonical `##` section order is respected; extra sections come after
         `Do's and Don'ts`.
   - [ ] `primary` exists; every token reference resolves; no inline hex in
         component entries where a colour token exists.
   - [ ] All interactive components have focus and state specs; touch targets
         are ≥ 44×44px on mobile.
   - [ ] Typography table covers every typography token; font substitutes are
         documented.
   - [ ] Every layout component has explicit reflow rules for each named
         breakpoint.
   - [ ] `Known Gaps` honestly records assumptions and unverified states
         (including accessibility intent if unspecified).
4. Offer to apply the design system to the project's CSS, but do not change
   application code without confirmation.
