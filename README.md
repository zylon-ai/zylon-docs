# Zylon Docs

To edit these docs you don't need any tool but Mintlify CLI is highly recommended!

```
npm i -g mint
```

Open a local preview of your documentation with:

```
mint dev --port 3010
```

Review the docs at `http://localhost:3010` and edit them in your favorite editor.

## Theme maintenance

Dark mode follows the default warm stone `.dark` palette in `zylon-frontend/packages/ui-v2/styles.css`: neutral primary accents, warm surfaces and soft white borders. Keep the hosted settings in `docs.json` and dark-only overrides in `style.css` aligned with `offline/assets/site.css`. The frontend's optional `.retro` palette is separate. Light mode keeps its existing purple accents.

Mintlify [loads custom CSS automatically](https://www.mintlify.com/docs/customize/custom-scripts); keep hosted overrides scoped to `.dark` and check the rendered hooks when upgrading Mintlify. Preview both renderers at desktop, tablet and mobile sizes in both themes, including cards, code, callouts, search, collection menus and mobile navigation. Verify English and Spanish pages for each release and Zylon Code; capture before/after dark screenshots and compare light mode for regressions. Hosted search results need a deployed preview; the offline search can be checked locally.

## Documentation versions

Mintlify’s version selector lists all releases in English and Spanish.

- **1.57** remains available at its canonical paths `/en/v1.57/...` and `/es/v1.57/...`. Its content retains the documentation restored from commit `77bc5d9fa9789d4a7b8677e20f2b44b0558830c8`, immediately before the 1.58 merge, with navigation corrections from the browser audit.
- **1.58** remains available at its canonical paths `/en/v1.58/...` and `/es/v1.58/...`. It includes the 1.58 changelog, upgrade instructions, and API migration guide.
- **1.59** is the default. Its canonical paths are `/en/v1.59/...` and `/es/v1.59/...`, and its pages and snippets use the `v1.59` directory. Existing unversioned `/en/...` and `/es/...` URLs redirect to the matching 1.59 pages.
- **2.0** is the upcoming release, labelled so in the version menu. Its canonical paths are `/en/v2.0/...` and `/es/v2.0/...`, and its pages and snippets use the `v2.0` directory. It starts as a copy of 1.59; its operator manual is written for zylonctl, which replaces zylon-cli.

The Zylon product’s `navigation.products[].versions` entries in `docs.json` own their language navigation. Keep 1.59 first as well as `default: true`: Mintlify uses the first version for fresh visits to the site root. Unversioned bookmarks redirect to the default release, and the version guard enforces this. Pages reached through in-content links are registered in hidden navigation groups so direct links retain the right release and language. Keep new pages registered even when they should not appear in the sidebar.

The version menu opens the same path in the other release, so every page needs an equivalent there. A new page gets a hidden availability page in the older releases, marked `{/* version-availability */}`, which says where to read it. A page that a release drops becomes a redirect inside that release, to the page that covers it now. A page nobody has written yet is marked `{/* to-write */}`.

Keep the language first and the version second in page URLs for each release so Mintlify can match translations and versions without resetting the language or page. Keep internal links within the selected version. Use the matching `snippets/v<release>/<language>/` directory for installation snippets. Only 1.57 uses `snippets/<language>/`. Shared images remain under `images/`. API reference pages are maintained directly in the versioned MDX files; OpenAPI JSON snapshots are not required to render them. The legacy sync workflow and helper scripts remain separate maintenance tooling.

The `Validate versioned docs` GitHub Actions check runs the version guard and redirect regression tests on pull requests and pushes to `main`. Before opening a PR:

```sh
python3 scripts/check-doc-versions.py
python3 scripts/check-zylonctl.py
python3 -m unittest discover -s scripts/tests
bash -n update-spec.sh
mint broken-links
mint dev --port 3010 --no-open
```

Check version and language switching on an API page, the migration guide and an installation page with imported snippets. The version guard checks every release for snippet imports, version-specific links, home and section redirects, and release labels. On promotion, remove the preview badges and update the default and unversioned redirects together. Keep the release constants in `scripts/check-doc-versions.py` and the airgap matrix in `.github/workflows/validate-offline-docs.yml` in sync. Preserve the 1.57 URLs, compatibility redirects, and snapshots.

Home and section landing pages use an explicit `overview` slug so Mintlify can match equivalent pages when switching releases. Existing section-root and `/index` URLs both redirect directly to the corresponding `/overview` page. Never redirect an `/index` alias to its parent path: Mintlify production normalizes these to the same route, creating a self-redirect even when the local preview works. The version checker rejects normalized self-redirects, conflicting aliases, and redirect chains or cycles. Hidden 1.57 landing pages explain topics first documented in 1.58 and link to that release, without asserting feature availability in 1.57. Historical 1.57 upgrade guides explicitly link to the frozen 1.57 preset reference even when read from a later release.

After publishing, verify the deployed home, section pages, and old bookmarks with real redirect traces. The local preview does not establish hosted routing or search-index behavior. If Cloudflare serves stale HTML or cached redirects, [purge the affected documentation URLs or hostname](https://developers.cloudflare.com/cache/how-to/purge-cache/) after the Mintlify deployment completes, then repeat the public checks. Scope the purge to `docs.zylon.ai`, including affected entry points, legacy aliases, and discovery files. Review the cache rules so documentation HTML and redirects honor origin `Cache-Control` headers; a browser refresh or query parameter may still hit the same edge cache.

## The 2.0 operator manual

The 2.0 operator manual is about zylonctl, and a check compares its pages with the program. `scripts/zylonctl.json` has every command, page of the console, setting and label of zylonctl. zylonctl writes it, together with the page `operator-manual/cli/reference` in both languages, so don't edit those three files. After a new version of zylonctl, write them again from a checkout of `zylon-ctl` and commit what changed:

```sh
bun run manual PATH-TO-ZYLON-DOCS
```

Then compare the pages with it. The check says the file, the line, what doesn't exist and the nearest thing that does:

```sh
python3 scripts/check-zylonctl.py                      # every problem
python3 scripts/check-zylonctl.py operations/backup    # only in the files with this in their path
python3 scripts/check-zylonctl.py --summary            # how many problems each file has
```

It reads what follows these rules, so write with them:

| In a page | How to write it |
|---|---|
| A command | In backticks or in a `bash` block: `` `zylonctl backup create` ``. What a command prints goes in a `text` block. |
| A place in the console | In bold with `›`, from the group in the sidebar: `**Configuration › Workspace & tools › Assistant name**`. Other applications, such as the Backoffice, keep `>`. |
| A button or a label | In bold inside `<Tab title="Console">` (`<Tab title="Consola">` in Spanish), with the words on the screen, in English in both languages. In those tabs, bold is only for what the screen says. |
| A picture of the console | `![What it shows](/images/v2.0/console/acme-prod--backups.png)` |

It also fails on the names of the old tool (zylon-cli and its settings file) outside `from-zylon-cli` and the changelog, on a page that zylonctl links to and isn't there, and on a page still marked `{/* to-write */}`. It is a step of `Validate versioned docs`, which passes when every page is written.

Pictures of the console show made-up instances, never a real one. Their name says what they show: the instance, two hyphens and the page, as in `acme-prod--backups` (`bun run preview` in `zylon-ctl` has the instances). Write the picture in the page first, and then take it from `zylon-ctl`. They are 1100 × 750 in the light theme, the same for both languages:

```sh
bun run manual:pictures PATH-TO-ZYLON-DOCS --new    # the ones that aren't there yet
bun run manual:pictures PATH-TO-ZYLON-DOCS          # all of them again, after the console changed
```

## Zylon Code manual

The bilingual user manual starts at `/zylon-code` (English) and `/zylon-code/es` (Spanish). It has 86 pages per language with its own complete sidebar. `docs.json` keeps the existing Zylon navigation under the Zylon product and adds a hidden Zylon Code product. Each manual page carries `noindex: true`. This is unlisted documentation: anyone with the URL can read it after deployment. [Mintlify's hidden-page reference](https://www.mintlify.com/docs/organize/hidden-pages) explains navigation and indexing behavior.

Edit the matching English/Spanish MDX files together and keep both sidebar groups in the same order. Use the native language picker to change language; do not add translated-page links below the article. Spanish is the default language for navigation entry points.

Before previewing:

```sh
python3 scripts/check-zylon-code-docs.py
mint broken-links
mint dev --port 3010 --no-open
```

Product screenshots live in `images/zylon-code/screenshots/`, with a localized image for each interface state. Refresh the Spanish application states, then repeat them in English. Use an isolated Desktop build of the documented `main` revision, a demonstration project and a local model fixture; label fixture/model limitations in the capture record and never publish credentials. License bypasses are limited to a local capture build and loopback domains, and must never enter a release or this documentation repository. The first-task archives are `files/zylon-code/first-task-desktop-en.zip` and `files/zylon-code/first-task-desktop-es.zip`. Each contains two plain Markdown documents for a workshop-plan task; no terminal, runtime, package manager or dependency installation is needed. Retired tutorial and capture evidence stays outside published assets.

Review the two landing pages, a nested plugin guide and an existing main-doc page. Site search is unavailable in local preview; check hosted search and sitemap exclusion after a preview deployment. Optional provider instructions require separate testing with their runtime and credentials.

## Beta feature warnings

Mark Beta features in cards and changelog entries with `<Badge color="orange" size="xs">Beta</Badge>`. Place the localized warning card at the top of the feature page, following the former upcoming-release notice pattern:

```mdx
import BetaFeature from "/snippets/v1.59/en/beta-feature.mdx";

<BetaFeature />
```

Use `/snippets/v1.59/es/beta-feature.mdx` on Spanish pages. Inside `<Update>` entries, paste the snippet's `<Warning>` markup directly and name the affected feature in its bold heading; Mintlify compiles those entries separately. Native badges and warning cards render in Mintlify and the offline bundle.

## Offline documentation

`offline/` renders the same registered MDX pages and local assets as a standalone site under `/docs`. It uses its own open-source renderer, navigation and local search; it does not ship the Mintlify application or require Enterprise export. External videos remain clearly marked online links. See [the offline build guide](offline/README.md) for build, container and verification steps.

Release images default to the complete versioned site: `AIRGAP_VERSION` is empty in the root `.env.airgap` file. The manual publication workflow accepts an optional `AIRGAP_VERSION` input to generate a selected bilingual image without a version picker or version segments in article routes. Explicit manual selections use independent tags such as `1.1.0-airgap-1.58`, so they coexist with the base release image. Empty input uses the committed setting; unknown selections include all versions. Mintlify navigation and all source versions remain unchanged. See [airgap version selection](offline/README.md#select-an-airgap-version).
