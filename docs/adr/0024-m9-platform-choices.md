# 0024 M9 platform choices: translations, logo images, audit archives, inbox audit, edit keeps the file

- Status: accepted
- Date: 2026-12-17
- Decided by: the owner, before M9
- Settles: the four questions of the M9 plan, and the edit of an entry with a file (decided while building attachments). Amends ADR 0011 for inbox writes (see 4). Overrides today's update outcome for an untouched file field (see 5).

## Context

- The rebuild's message files exist in English only. 1,238 of its 1,754 strings match today's English text exactly, so today's translations cover them. Today's GHG form labels were translated from a database cache (`ui_translations`, `ui_translations_v2`, filled by Google through seed scripts) and an offline catalog in the message files (`translations.md`, "Translate a form schema"). That cache is not in this repository or the golden data.
- The organization logo upload decodes PNG, JPEG, WebP and SVG, trims, measures and converts SVG and WebP to PNG (`_platform/files-and-storage.md`, "Upload contracts"). Pillow 13 is already installed as a dependency of python-pptx. Gotenberg's Chromium can draw an SVG to PNG.
- Today's audit archive script deletes archived rows with a root connection (`audit.md`, O10). The rebuild's trigger refuses DELETE for every role, the owner included (ADR 0011).
- Marking a notification read and clearing an inbox write no audit row today (`notifications.md`, "Clear (user inbox)"). The operation layer refuses a save with no audit row.
- Today's edit form shows an entry's file as "Current" (`form-engine/FormEngine.tsx:654-658`) but sends the file field as `info[<file field>]`, empty for an entry inserted with a file (insert stores `supporting_doc`, the field is mostly `supporting_document`). The update then treats the file as removed: it deletes the object, clears `file_url` and counts the edit as a change, so an Accepted entry goes back to Review and leaves the reports until approved again (`update/route.ts:193-231`, `:262-271`).

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Translations | **Export of today's translation cache, Claude for the rest** | Today's labels exactly; a bridge task in the old repository |
| | Claude only | No bridge task; labels may differ from today's |
| | Google at run time | As today; a paid service outside the stack |
| | English where nothing matches | No work; part of the UI stays English |
| Logo images | **Pillow, SVG drawn by Gotenberg** | No new library; SVG checks need Gotenberg up |
| | Pillow and resvg-py | Self-contained; a new native dependency |
| Audit archives | **Move to M11** | Nothing to archive before M11 imports history; M11 converts today's archive files anyway |
| | Build in M9 | Needs a DELETE exception in the audit trigger now |
| Inbox writes | **Audited, hidden from the organization's log** | The operation layer stays whole; extra rows only staff see |
| | Plain writes, no audit | As today; a write path outside the operation layer |
| Edit with a file | **The form starts with the stored file; leaving it keeps it** | What the screen shows is what is saved; differs from today's outcome |
| | Today's behaviour | Identical; an untouched edit silently drops the file and the approval |

## Decision

1. **Translations.** A bridge task in the old repository exports `ui_translations`, `ui_translations_v2` and the per-locale question names in `questions` (no client data). Strings that match today's English take today's translation. What is left is translated once with Claude, checked for placeholders, numbers and units, and committed as reviewed message files. No translation runs at request time. The ICU files stay the single source (ADR 0004, C1).
2. **Logo images.** Pillow becomes a direct dependency. An SVG is checked as text and drawn to PNG by Gotenberg's screenshot route, without network access (ADR 0022).
3. **Audit archives move to M11**: the archive register, the archive command, archived rows in the log screens and exports, and the archive download. The audit trigger keeps refusing DELETE for every role.
4. **Inbox writes are operations.** Mark read and clear write an audit row like every other save. `audit/visibility.py` keeps them off the organization's Audit Logs; only Growlity's log screens show them.
5. **An edit keeps the file it shows.** The entry form starts the file field with the stored key (`file_key`), so saving without touching it keeps the object, `file_key` and, when nothing else changed, the approval. The field then also stores the key under the file field in `info`. Removing the file stays an explicit action and behaves as today. This overrides only the outcome of an untouched file field in `files.md` (edit) and `entries.md` E3; a new or removed file works as today.

### Amendment: form labels (M9 part C)

- Form labels are not ICU messages. They live in flat per-locale files, `backend/ghg/labels/<locale>.json`, as `{English text: translation}`, because form texts contain dots ("e.g. 18") that ICU message keys can't hold, and because today's translator looked them up by their text. Only texts in the rebuild's form definitions are written (`manage.py build_form_labels`); question names and titles per locale sit beside them in `questions.json`.
- Today reads one cache table, chosen by a setting (`ENABLE_I18N_V2`, on in today's environment): `ui_translations_v2`. The generator follows today's order (v2, the offline catalog, the Enter/Select templates) and uses the legacy `ui_translations` row only to fill a text that none of those translates, never over v2, the catalog or a template. Texts still missing are translated once and reviewed, as decision 1 says.

## Consequences

- Bridge task B3 (translation export) joins B1 and B2 in `docs/build-plan.md`, needed by M9 part C.
- The stack table names Pillow.
- `docs/adr/README.md` moves audit archives to M11. The audit XLSX export needs no new library: XlsxWriter is in the stack since ADR 0020.
- Upload bookkeeping (`ghg.start_upload`, module `files`) gets the same treatment as inbox writes: audited, off the organization's log.
