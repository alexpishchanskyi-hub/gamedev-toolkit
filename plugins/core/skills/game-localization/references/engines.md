# Engine translation pipelines

## Engine notes

**Godot 4.** CSV: the first column holds the keys (case-sensitive), the top-left cell is
ignored, and every other header must be a locale code (`en`, `pt_BR`, `zh_Hans`) or start
with `_` (comment column). Godot 4.6+ also reads `?context` and `?plural` columns. Save as
UTF-8 without BOM, then add the generated `.translation` files (or `.po` files) under
Project Settings > Localization > Translations. Translate in code with `tr()`, `tr_n()`
(plurals) and a context argument (`tr("Shop", "Main Menu")`); in C# `Tr()` / `TrN()`.
`Label` and `Button` text that equals a key is translated automatically. For gettext,
generate the `.pot` from Project Settings > Localization > POT Generation, then
`msgmerge --update fr.po messages.pot` for each language.

**Unity (Localization package).** String Tables round-trip through CSV with the CSV
extension: a `Key` and/or `Id` column plus one column per locale named like `English(en)`,
with optional `... Comments` columns. Check the CSV after translators send it back, then
import with "CSV (Merge)" to keep existing entries. Smart Strings (`{count:plural:one|{} items}`)
are compared by their selector name (`{count}`).

**Unreal Engine.** Localization Dashboard: Gather Text, Export Text (one `.po` per culture
under `Content/Localization/<Target>/<culture>/`), translate, Import Text, Compile Text. Run
the checker on the exported `.po` files before importing. `msgctxt` is `Namespace,Key`;
`FText::Format` placeholders are `{0}` or `{Name}`. String Table CSVs (`Key,SourceString`)
hold only the source language, so the checker skips them.
