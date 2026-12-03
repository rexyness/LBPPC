# Fonts LBPPC's overlay can draw the on-screen keyboard with

Research for [rexyness/LBPPC#3](https://github.com/rexyness/LBPPC/issues/3), part of the map [#1](https://github.com/rexyness/LBPPC/issues/1). It lays out facts and trade-offs. The choice belongs to "Which font the on-screen keyboard uses in LBPPC" ([#7](https://github.com/rexyness/LBPPC/issues/7)).

Sources, pinned:

- **LBPPC** at `e8e231a` (paths are relative to the repo root).
- **lbp3-recompiled** at `0598ebb` (`runtime/src/ui/...`, `data/osk/...`).
- **Dear ImGui** `1.92.9b`, the submodule `gpu/third_party/imgui` at [`f1cc2ae`](https://github.com/ocornut/imgui/tree/f1cc2ae15e53a861a874c3034aae6798fde194ab). Its `imgui_draw.cpp` and `imgui.h` match upstream byte for byte, apart from line endings, so the line numbers below hold upstream.
- **Proton** `proton_10.0` [`e91ca2b`](https://github.com/ValveSoftware/Proton/tree/e91ca2be0df2cef4c230cbbc0b86604d73a0bbf6) and `proton_11.0` [`e78e123`](https://github.com/ValveSoftware/Proton/tree/e78e12322b45bb31e95420a98d41e9aa13c2c07f).
- **Proton's Wine** `proton_10.0` [`b8fdff8`](https://github.com/ValveSoftware/wine/tree/b8fdff8e1f855b5276ec4ddca0f31b2792554322) and `proton_11.0` [`957ac7c`](https://github.com/ValveSoftware/wine/tree/957ac7cfa4f533fe995b3cccdddf9646b25f16f0).
- **Upstream Wine**, through the GitHub mirror at [`7736055`](https://github.com/wine-mirror/wine/tree/7736055841885e460a84012193d799a8fd3be713).
- **shadPS4** `main` at [`e771049`](https://github.com/shadps4-emu/shadPS4/tree/e771049b94e75517dbb8504ed159b0dce81f33b6).

## The short answer

- **Two embedded fonts already cover every character the keyboard draws: DejaVu Sans and Inter.** Every key label on all eight pages, the badges, the title and counter, and the English word list are covered (225 code points, measured). Neither font adds a byte to the build.
  - **Inter** comes in the two weights the keyboard uses, Regular for text and SemiBold for keys. It is also what today's text box draws with under the default look.
  - **DejaVu Sans** is the atlas default, in one weight only.
- **Every button shape is drawn with ImGui draw-list primitives, so none needs a glyph.** That covers the Triangle, Square, Circle and Cross icons, the shift and caps-lock arrows, backspace, and the four arrow keys.
- **The only symbol-font characters in the tables are never drawn.** They are ⌨, ☉ and ⌖, on keys that are gaps in this port.
- **Under Proton or Wine there is no Segoe UI.** Proton links its own fonts into `C:\windows\Fonts` (Liberation Sans as `arial.ttf`, Noto-based `micross.ttf`, CJK stand-ins), and none of them is Segoe UI. The native AppImage has no system-font code at all.
- **lbp3-recompiled's choice of Segoe UI and Segoe UI Symbol would lose its look off Windows.** Segoe UI's licence also rules out bundling it.
- **ImGui 1.92 rasterises glyphs on demand,** so glyph ranges no longer matter and adding a font costs almost nothing at start-up. The cost moves to the first time the keyboard opens.
- **The keyboard's glyphs add an estimated 1.1 to 1.2 MiB to the RGBA32 atlas at 1080p, and 2.1 to 2.2 MiB at 4K.** These are glyph pixels before packing, held twice: once in CPU memory, once on the GPU.

## 1. What the overlay embeds now

**`bb_font_ttf` is DejaVu Sans.**

- `gpu/CMakeLists.txt:298-301` points `BB_FONT_PATH` at `third_party/fonts/DejaVuSans.ttf`. `gpu/CMakeLists.txt:609-610` does the same for `shared-graphics-overlay-test`.
- `gpu/shim/bbport_overlay.cpp:63-86` `.incbin`s it into `.rdata` on Windows and `.rodata` elsewhere.
- The file is DejaVu Sans Book, "Version 2.37" (its `name` table), 759,676 bytes.

**DejaVu Sans's licence is the Bitstream Vera licence, plus the Arev licence for the glyphs taken from Arev.** DejaVu's own changes are public domain. The text is in `gpu/third_party/fonts/LICENSE-DejaVu.txt:1-2` and on the [DejaVu licence page](https://dejavu-fonts.github.io/License.html).

- **Bundling is allowed.** The fonts may go into a larger package, but not be sold by themselves.
- **Modified versions must be renamed.**

**It is loaded once, at the overlay's 18 px base size** (`bbport_overlay.cpp:3473-3482`).

- It is loaded with `FontDataOwnedByAtlas = false`, so the embedded bytes are used in place and not copied (`imgui.h:3616`, `imgui_draw.cpp:3752-3755`).
- Its `GlyphRanges` are Default plus Cyrillic plus the overlay's own UI strings. Under ImGui 1.92 those ranges no longer limit anything (section 6).
- **In the Windows build only, for zh, ja or ko overlay text, CJK fonts from `%WINDIR%\Fonts` are merged into it.** That covers the Windows exe under Proton and Wine too. The code (`bbport_overlay.cpp:3484-3495`) merges each of `msyh.ttc`, `YuGothM.ttc`, `msgothic.ttc` and `malgun.ttf` that exists. It keys on the overlay's language (`Fsr41Ui::Language()`, list at `gpu/shim/bbport_fsr41_ui.h:12`), not the game's.

**The overlay also embeds LittleBigPlanet 3 PC's menu fonts** (`gpu/shim/lbp3_ui_style.cpp:6-31`, `gpu/CMakeLists.txt:302-306`). `Lbp3Ui::LoadFonts` adds them right after DejaVu (`bbport_overlay.cpp:3496-3498`, `lbp3_ui_style.cpp:101-123`).

| File (`gpu/third_party/fonts/`) | Bytes | Version | Licence (file in the same folder) |
|---|---:|---|---|
| `DejaVuSans.ttf` | 759,676 | 2.37 | Bitstream Vera + Arev (`LICENSE-DejaVu.txt`) |
| `Inter-Regular.ttf` | 411,640 | 4.001 | SIL OFL 1.1 (`LICENSE-Inter.txt`) |
| `Inter-SemiBold.ttf` | 419,744 | 4.001 | SIL OFL 1.1 |
| `tabler-icons.ttf` (merged into Inter and Fredoka) | 2,382,348 | | MIT (`LICENSE-TablerIcons.txt`) |
| `Fredoka-SemiBold.ttf` / `Fredoka-Bold.ttf` | 50,104 / 49,908 | | SIL OFL 1.1 (`LICENSE-Fredoka.txt`) |
| `PatrickHand-Regular.ttf` | 214,772 | | SIL OFL 1.1 (`LICENSE-PatrickHand.txt`) |

**Both packagers copy every `LICENSE-*.txt` from that folder into the package's `licenses/`** (`packaging/windows/package.sh:90`, `packaging/linux/package.sh:110`). A new font with its own `LICENSE-<name>.txt` ships its notice without further work.

**Which font today's text box uses depends on the menu's "Look":**

- `TextEntryBox` (`bbport_overlay.cpp:2903`) draws the typed text with the current font at 1.4x (`:2917-2918`).
- Each frame pushes Inter Regular for every look except the Plain one (`StyleFont`, `bbport_overlay.cpp:1749-1752` and `:3882-3885`).
- The default look is Stitched (`gpu/shim/bbport_settings.h:41,235`). So by default the text box draws with **Inter Regular**, and with DejaVu Sans only under the Plain look.
- If Inter fails to load, every look falls back to Plain (`bbport_overlay.cpp:1727-1735`).

## 2. What the keyboard needs

### 2a. Key labels: a closed set

These are generated from `runtime/src/ui/osk_tables.inc` by parsing every `KEY*` entry (452 entries on 8 pages). Character keys are listed as drawn. Some keys type two characters (`()`, `[]`, `{}`, `¡!`, `¿?`).

| Page (`osk_tables.inc`) | Character keys |
|---|---|
| Latin lower (`:26-87`) | `1-0 q w e r t y u i o p a s d f g h j k l ' z x c v b n m , . ?` |
| Latin upper (`:89-150`) | `1-0 Q-P A-L " Z-M - _ /` |
| Symbols 1 (`:152-209`) | `` ! ? " ' # % ( ) () / - _ , . : ; * + = & < > @ [ ] [] { } {} \ \| ^ ` $ € ´ ‘ ’ `` |
| Symbols 2 (`:211-268`) | `‚ “ ” „ ~ ¡ ¡! ¿ ¿? ‹ › « » ° ª º × ÷ ¤ ¢ ¥ £ ₩ § ¦ µ ¬ ¹ ² ³ ¼ ½ ¾ № ·` |
| Specials 1 (`:270-342`) | `à á â ã ä å ą æ ç ć è é ê ë ę ğ ì í î ï ı ł ñ ń ò ó ô õ ö ø œ ś ş š ß ù ú û ü ý ÿ ź ż ž ð þ` |
| Specials 1 upper (`:344-416`) | `À Á Â Ã Ä Å Ą Æ Ç Ć È É Ê Ë Ę Ğ Ì Í Î Ï İ Ł Ñ Ń Ò Ó Ô Õ Ö Ø Œ Ś Ş Š ß Ù Ú Û Ü Ý Ÿ Ź Ż Ž Ð Þ` |
| Specials 2 / upper (`:418-542`) | `ÿ ź ż ž ð þ` / `Ÿ Ź Ż Ž Ð Þ` |

**Function-key labels** are `@#:`, `à`, `ABC`, `Space`, `>` and `<`. The Done key shows "Done", "Send", "Search" or "Go" (`osk_overlay.cpp:800-807`).

**221 code points in total, 127 of them non-ASCII:**

| Block | Count | Non-ASCII members |
|---|---:|---|
| Latin-1 Supplement | 87 | 23 signs (¡ ¢ £ ¤ ¥ ¦ § ª « ¬ ° ² ³ ´ µ · ¹ º » ¼ ½ ¾ ¿) and all 64 of À–ÿ (× and ÷ included) |
| Latin Extended-A | 29 | Ą ą Ć ć Ę ę Ğ ğ İ ı Ł ł Ń ń Œ œ Ś ś Ş ş Š š Ÿ Ź ź Ż ż Ž ž |
| General Punctuation | 8 | ‘ ’ ‚ “ ” „ ‹ › |
| Currency Symbols | 2 | ₩ € |
| Letterlike Symbols | 1 | № |

**The tables also hold ⌨ (U+2328), ☉ (U+2609) and ⌖ (U+2316), but they are never drawn.** They are on the language-switch key (`kLanguageSwitchLabel`) and the motion-control key (`kControlModeGyroLabel`), `osk_tables.inc:23-24`. With the Menu key, these are gaps in this port (`osk_tables.inc:7-9`): `Enabled()` returns false for them (`osk_model.cpp:42-53`), and `Compute` lays out no box for a key that isn't enabled (`osk_overlay.cpp:606`). **So the keyboard never needs a symbol font for its keys.**

### 2b. Shapes: no glyphs

**Every non-text mark is drawn with `ImDrawList` primitives:**

- **PlayStation icons** (Triangle, Square, Circle, Cross): `DrawIcon`, `osk_overlay.cpp:646-665`. It draws the TRI and SQR tokens in hotkey badges (`:674-694`, `:715-734`) and the close button's Circle (`:987`).
- **Shift outline, shift filled, caps lock:** `DrawShiftArrow`, `:742-760`.
- **Backspace and the four arrows:** `DrawGlyph`, `:762-798`.
- **Key backgrounds, borders, badges, the prediction bar and the caret** are rects and lines (`:809-856`, `:858-920`, `:923-994`).

LBPPC's menu skin already does the same: "Arrows as triangles (no glyph needed)" (`gpu/shim/bbport_menu_skin.cpp:192`).

### 2c. Other text: badges, title, counter and suggestions are closed; the text field is open

- **Hotkey badges** use `L1 L2 L3 R1 R2 R3 +` (`osk_tables.inc` hotkeys, plus `R3` in front of the first suggestion, `osk_overlay.cpp:976-978`).
- **Title fallback and counter:** "Enter text", the digits and `/` (`osk_overlay.cpp:938-943`).
- **Word list** (`data/osk/words_en.txt`): 94 distinct characters.
  - All of them are ASCII or in À–ÿ, except U+03B7, U+03BF and U+03C5 (Greek).
  - Those three appear in 13 entries that are English words spelt with a Greek look-alike letter, such as `yοu` (line 8404, count 3225), `tο` (9820) and `οf` (14912).
  - They are flaws in the list, not a font need. See section 7.
- **The text field, the title and the placeholder are an open set.**
  - The title and placeholder come from the game (`osk_overlay.cpp:943`, `:875`).
  - The field holds the game's starting text and whatever is typed (`:868`). The map settles that PC-keyboard typing goes into it.
  - No font covers that set in full. Section 3 says what each option does with it.

### 2d. Two weights, and sizes

lbp3-recompiled draws with two fonts (`runtime/src/ui/overlay.cpp:99-107`, `overlay_layers.h:22-23`):

- `host::Font()` is Segoe UI, for the title, counter, text field, suggestions and badges.
- `host::KeyFont()` is Segoe UI Semibold, for the key labels.

Each has Segoe UI Symbol merged in when it is present (`overlay.cpp:43-54`).

Pixel sizes are `base × s`, with `s = min(w/1920, h/1080)` (`osk_overlay.cpp:540`):

| Text | Font | Base px | 720p | 1080p | 1440p | 4K |
|---|---|---:|---:|---:|---:|---:|
| Typing keys, 6-row pages (`:842`) | keys | 34 | 23 | 34 | 45 | 68 |
| Typing keys, 7-row Specials pages (`:842-843`, 34 × 34.3/45) | keys | ≈26 | 17 | 26 | 35 | 52 |
| Function-key labels (`:842`) | keys | 25 | 17 | 25 | 33 | 50 |
| Text field (single / multi-line, `:865`) | text | 32 / 30 | 21 / 20 | 32 / 30 | 43 / 40 | 64 / 60 |
| Title, suggestions (`:944`, `kBarText` `:252`) | text | 26 | 17 | 26 | 35 | 52 |
| Counter (`:940`) | text | 19 | 13 | 19 | 25 | 38 |
| Hotkey badges (`:703`) | text | max(8, 16s) | 11 | 16 | 21 | 32 |

A label too wide for its key is shrunk to fit (`:845-849`), so that key gets a size of its own. ImGui rounds every size to a whole pixel (`imgui_internal.h:3395`, `imgui_draw.cpp:5430-5432`).

## 3. Coverage, measured

**Method.** fontTools isn't installed, so coverage was read with a small standard-library Python reader of each font's `cmap` table (formats 4 and 12), run with `-I`. A code point counts as covered when it maps to a glyph other than 0. The reader tells fonts apart: it finds Fredoka without Latin Extended-A, Patrick Hand without `µ`, and Segoe UI Symbol without most accented letters. Those match what the fonts are for. It reads `cmap` only, so a font that maps a code point to an empty or wrong outline would pass. The needed set is the 221 label code points (2a), plus the badge, title and counter characters, plus the word list (2c): 225 in all.

| Font file | Bytes | Of the 225, missing | ⌨ ☉ ⌖ (never drawn) | U+FFFD |
|---|---:|---|---|---|
| DejaVu Sans 2.37 (in repo) | 759,676 | **none** | has ⌨ ☉, not ⌖ | yes |
| Inter Regular 4.001 (in repo) | 411,640 | **none** | none | no |
| Inter SemiBold 4.001 (in repo) | 419,744 | **none** | none | no |
| Fredoka SemiBold / Bold (in repo) | 50,104 / 49,908 | 24: Latin Ext-A (Ą ą Ć ć Ę ę Ğ ğ İ Ń ń Ś ś Ş ş Ź ź Ż ż), ₩, №, Greek | none | no |
| Patrick Hand (in repo) | 214,772 | µ, ₩, №, Greek | none | no |
| Segoe UI 5.62 (Windows 10) | 955,804 | **none** | none | yes |
| Segoe UI Semibold (Windows 10) | 971,080 | **none** | none | yes |
| Segoe UI Symbol (Windows 10) | 2,454,728 | 22: most of Latin Ext-A, ₩ | all three | no |
| Noto Sans 1.04 Regular / Bold (an older release) | 398,968 / 398,652 | **none** | none | yes |

**Segoe UI covers all 225 on its own, so Segoe UI Symbol added nothing the keys draw.** It only supplied the three gap glyphs, which are never drawn.

**Where a glyph is missing, ImGui draws the font's fallback.** It picks the first of U+FFFD, `?` and space that the font has (`imgui_draw.cpp:3855-3860`). Inter has no U+FFFD, so a missing character shows as `?`.

**On the open set (2c), the in-repo fonts differ:**

- **DejaVu Sans** has 5,918 mapped code points. In the Windows build it also gets the CJK merge above, but only when the overlay's language is zh, ja or ko. Going by the code path and the font lists in section 4 (not run): Windows can merge up to four files, Proton two (`msgothic.ttc`, `malgun.ttf`), and plain Wine none.
- **Inter** has 2,852: Latin, Cyrillic and Greek. Tabler's icons are merged in at load (Private Use Area, `lbp3_ui_style.cpp:110-115`), but nothing is merged in for CJK.
- **The native Linux build** compiles no system-font code (`#ifdef _WIN32`, `bbport_overlay.cpp:3484`). It gets only the embedded fonts.

## 4. Under Proton or Wine (Steam Deck), and on the AppImage

**LBPPC can reach the Steam Deck two ways.** Its README lists an experimental AppImage (`README.md:86`). The Windows build also runs under Wine and Proton: 0.2.0 has a Wine/Proton timing fix (`docs/releases/0.2.0.md:211`, `src/compat_win.c:120-153`).

**Windows exe under Proton:**

- **What `%WINDIR%\Fonts` holds.** `create_fonts_symlinks` links every `.ttf` and `.ttc` in Proton's `files/share/fonts/` and Wine's `files/share/wine/fonts/` into the prefix's `drive_c/windows/Fonts` (`proton` script, `proton_10.0`, [L864-L880](https://github.com/ValveSoftware/Proton/blob/e91ca2be0df2cef4c230cbbc0b86604d73a0bbf6/proton#L864-L880), directories at [L521-L523](https://github.com/ValveSoftware/Proton/blob/e91ca2be0df2cef4c230cbbc0b86604d73a0bbf6/proton#L521-L523)).
- **Proton's own fonts.** `Makefile.in` builds and copies the following ([`proton_10.0` L827-L1031](https://github.com/ValveSoftware/Proton/blob/e91ca2be0df2cef4c230cbbc0b86604d73a0bbf6/Makefile.in#L827-L1031)):
  - `arial.ttf` and `arialbd.ttf`, which are Liberation Sans renamed. The Makefile says "This font is not Arial."
  - `times.ttf` and `georgia.ttf` (Liberation Serif), and `cour.ttf` and `courbd.ttf` (Liberation Mono).
  - `msyh.ttf`, `simsun.ttc` and `malgun.ttf`, built from Source Han Sans.
  - `msgothic.ttc`, from Ume Gothic.
  - `micross.ttf` and `nirmala.ttf`, merged from Noto Sans fonts.
- **Proton 11.0 adds `msyhbd.ttf` and `lucon.ttf`** ([`proton_11.0` L1164-L1247](https://github.com/ValveSoftware/Proton/blob/e78e12322b45bb31e95420a98d41e9aa13c2c07f/Makefile.in#L1164-L1247)).
- **Wine's own TrueType fonts** are `marlett`, `symbol`, `tahoma`, `tahomabd`, `webdings` and `wingding`. Its `courier`, `fixedsys`, `ms_sans_serif`, `small_fonts` and `system` are bitmap fonts. The list is in `fonts/Makefile.in` in Proton's Wine ([`proton_10.0`](https://github.com/ValveSoftware/wine/blob/b8fdff8e1f855b5276ec4ddca0f31b2792554322/fonts/Makefile.in)) and upstream ([mirror](https://github.com/wine-mirror/wine/blob/7736055841885e460a84012193d799a8fd3be713/fonts/Makefile.in)).
- **Proton's `wine.inf` registers those files under the Windows font names** ([L610-L629](https://github.com/ValveSoftware/wine/blob/b8fdff8e1f855b5276ec4ddca0f31b2792554322/loader/wine.inf.in#L610-L629)). It maps the names "Segoe UI" and "Segoe UI Semibold" to Times New Roman ([L632-L633](https://github.com/ValveSoftware/wine/blob/b8fdff8e1f855b5276ec4ddca0f31b2792554322/loader/wine.inf.in#L632-L633); the same in `proton_11.0`, [L565-L566](https://github.com/ValveSoftware/wine/blob/957ac7cfa4f533fe995b3cccdddf9646b25f16f0/loader/wine.inf.in#L565-L566)). That replacement works only for GDI name lookups. It puts no `segoeui.ttf` file in the folder.
- **So there is no `segoeui.ttf`, `seguisb.ttf` or `seguisym.ttf` under Proton.** lbp3-recompiled's `LoadFont` would find none of them (`overlay.cpp:43-45`) and fall back to `AddFontDefault()`, ImGui's built-in font (`overlay.cpp:103-106`). How much of the 127 non-ASCII labels that font covers was not measured.
- **Of LBPPC's four CJK candidates, Proton has two:** `msgothic.ttc` and `malgun.ttf`. It ships `msyh.ttf`, not `msyh.ttc`, and has no `YuGothM.ttc`.

**Windows exe under upstream Wine.** Wine's `wine.inf` registers no TrueType font files or Segoe replacements ([L506-L526](https://github.com/wine-mirror/wine/blob/7736055841885e460a84012193d799a8fd3be713/loader/wine.inf.in#L506-L526)). Its own fonts are the list above, with no Segoe UI and none of the four CJK files. Whether a plain Wine prefix's `C:\windows\Fonts` holds Wine's own `.ttf` files as files was not checked, and it changes nothing here.

**Native AppImage.** The system-font code is Windows-only (`bbport_overlay.cpp:3484`). The keyboard gets exactly the embedded fonts, whichever the build embeds.

**The upshot:** only an embedded font looks the same on Windows, under Proton or Wine, and on the AppImage. DejaVu Sans and Inter are both embedded already.

## 5. Candidates and what each costs

All five options draw the button shapes as primitives (2b), so none needs a symbol or icon font.

| | Fonts (text / keys) | Covers the 225 | Added bytes | Licence | Same everywhere | Notes |
|---|---|---|---:|---|---|---|
| **A** | Inter Regular / Inter SemiBold | yes, measured | **0** (loaded at start, `lbp3_ui_style.cpp:101-123`) | SIL OFL 1.1, [LICENSE.txt](https://github.com/rsms/inter/blob/master/LICENSE.txt); notice already shipped | yes | The same two weights as lbp3-recompiled. It is today's text-box font under the default look. No CJK merge. `Lbp3Ui::Regular()` can be null (`bbport_overlay.cpp:1727-1735`), so the keyboard needs a DejaVu fallback. |
| **B** | DejaVu Sans Book for both | yes, measured | **0** (atlas default) | Bitstream Vera + Arev, [licence page](https://dejavu-fonts.github.io/License.html); notice already shipped | yes, except the CJK merge (Windows build only: up to 4 files on Windows, 2 under Proton, none under plain Wine or on the AppImage) | One weight, so the keys lose lbp3-recompiled's semibold contrast. Wide letterforms. |
| **C** | DejaVu Sans Book / DejaVu Sans Bold | Book measured; Bold not measured | ≈0.70 MB (matplotlib's vendored copy is [704,128 B](https://github.com/matplotlib/matplotlib/tree/main/lib/matplotlib/mpl-data/fonts/ttf); the 2.37 file wasn't measured) | as B | as B | DejaVu has no semibold. The Bold is heavier than Segoe UI Semibold. |
| **D** | Noto Sans Regular / Noto Sans SemiBold, static 2.015 | 1.04 copy measured (full); 2.015 not measured | 1,246,624 (hinted: [621,572 + 625,052](https://github.com/notofonts/notofonts.github.io/tree/main/fonts/NotoSans/hinted/ttf)) or 862,864 (unhinted: [431,364 + 431,500](https://github.com/notofonts/notofonts.github.io/tree/main/fonts/NotoSans/unhinted/ttf)) | SIL OFL 1.1, [OFL.txt](https://github.com/notofonts/latin-greek-cyrillic/blob/main/OFL.txt) (current releases; the 1.04 copy measured says Apache 2.0) | yes | shadPS4's own ImGui default font is Noto Sans Regular with Arabic, Thai, Symbols 2 and CJK merged in ([`font_stack.cpp` L132-L147](https://github.com/shadps4-emu/shadPS4/blob/e771049b94e75517dbb8504ed159b0dce81f33b6/src/imgui/renderer/font_stack.cpp#L132-L147), [`imgui_core.cpp` L94](https://github.com/shadps4-emu/shadPS4/blob/e771049b94e75517dbb8504ed159b0dce81f33b6/src/imgui/renderer/imgui_core.cpp#L94)). Its vertical metrics are closest to Segoe (below). |
| **E** | Segoe UI / Segoe UI Semibold from `%WINDIR%\Fonts`, falling back to A or B | yes on Windows | 0 | Microsoft's. The file's licence text (`name` ID 13, Segoe UI 5.62) allows use under the terms of the product it came with, embedding in content, and printing, and says "Any other use is prohibited." So it can't be shipped in LBPPC's package | **no** | Looks like lbp3-recompiled on Windows only. Under Proton, Wine or the AppImage it is the fallback, so there are two looks to check. |

**Changing the font shifts the keys' text, because the label sizes and the centring were tuned on Segoe UI.**

- Labels are centred with `CalcTextSize` plus fixed offsets: the badge text at `- size * 0.06f` (`osk_overlay.cpp:730`), the `yBias` under a badge (`:851`), and the field text at `- size * 0.62f` (`:890`).
- ImGui maps a font's `hhea` ascent minus descent to the pixel size (`imgui_draw.cpp:4725`, `stbtt_ScaleForPixelHeight`). How high capitals stand in that box differs by font. The values below come from each file's `hhea`, and from `OS/2` cap height or the top of `H`:

| Font | Cap height, share of the line | Caps centred at (0 = top) | Caps vs Segoe at the same px |
|---|---:|---:|---:|
| Segoe UI | 0.526 | 0.548 | 1.00 |
| Inter | 0.601 | 0.500 | 1.14 |
| DejaVu Sans | 0.626 | 0.484 | 1.19 |
| Noto Sans (1.04) | 0.524 | 0.523 | 1.00 |

- **With A or B, the labels draw 14-19 % larger and sit about 5-6 % of the line higher,** unless the sizes are scaled down (about 0.88 for Inter, 0.84 for DejaVu) and the offsets re-tuned.
- **D needs little re-tuning,** going by the 1.04 metrics.
- **E needs none on Windows,** but needs the A or B tuning for its fallback.

**What the facts favour, without deciding:**

- **A** costs nothing to ship, covers the set, gives the two weights the design uses, and looks the same on every platform. Its costs are re-tuning sizes and offsets, and no CJK fallback for game-supplied or typed text (the same as today's default text box).
- **D** buys Segoe-like metrics and shadPS4's own typeface for about 0.86 to 1.25 MB.
- **E** is the only way to match lbp3-recompiled pixel for pixel, and only on Windows.

## 6. ImGui glyph ranges, atlas memory and start-up time

**Glyph ranges no longer matter.**

- ImGui 1.92's Vulkan backend sets `ImGuiBackendFlags_RendererHasTextures` (`backends/imgui_impl_vulkan.cpp:1372`).
- With that flag set, the atlas builds without preloading anything. The `GlyphRanges` preload runs only for backends without it (`imgui_draw.cpp:3492-3496`, `:3537-3555`).
- Glyph loading consults only `GlyphExcludeRanges` (`imgui_draw.cpp:4532-4541`, `:4590`). `GlyphRanges` is marked `*LEGACY*` (`imgui.h:3625`).
- **So no font needs a range added for the keyboard, `picker_glyphs` included.** DejaVu Sans's Latin Extended-A, `€`, `₩` and `№` already load on demand even though they are outside the ranges passed at `bbport_overlay.cpp:3474-3482`.

**Start-up costs almost nothing.**

- With `FontDataOwnedByAtlas = false` the embedded bytes are not copied (`imgui.h:3616`, `imgui_draw.cpp:3752-3755`).
- `ImGui_ImplStbTrueType_FontSrcInit` (`imgui_draw.cpp:4698-4725`) only runs `stbtt_InitFont`, which reads the table directory. Nothing is rasterised.
- **Options A and B add no start-up work, because those fonts are loaded already.** C and D add one table-directory parse per file.
- The bytes do land in the executable: `.incbin` puts each whole file into read-only data (`bbport_overlay.cpp:63-84`, `lbp3_ui_style.cpp:18-23`). Only the pages touched get paged in.
- **E** would read each system file whole into heap memory: `AddFontFromFileTTF` loads it with `ImFileLoadToMemory`, and the atlas then owns that copy (`imgui_draw.cpp:3241-3245`).

**The cost moves to the first time the keyboard opens, and each time the resolution changes.**

- **Each (font, rounded pixel size) pair is a separate baked font.** It is created on first use (`imgui_draw.cpp:5426-5446`), and its glyphs are rasterised with stb_truetype as they are first drawn (`:4780-4812`).
- **Oversampling** is 2× horizontally up to 36 px and 1× above (`:3499-3505`).
- **The texture** is RGBA32 (`imgui_draw.cpp:2666`; asserted by the Vulkan backend, `imgui_impl_vulkan.cpp:740`). It starts at 512×128 and doubles, height first, up to 8192×8192 (`imgui_draw.cpp:2668-2671`, `:4204-4229`).
- **ImGui keeps a CPU copy of the pixels** (`ImTextureData::Pixels`, `imgui.h:3576`) as well as the GPU image.
- **When space runs out, sizes unused for two frames are dropped** before the texture grows (`imgui_draw.cpp:4236-4248`).

**An estimate of the keyboard's glyph pixels.** Each glyph's box was taken from the font's `glyf` table. The box was sized the way ImGui's loader sizes it (`imgui_draw.cpp:4780-4812`, 1 px padding), at the section 2d sizes. The estimate assumes every character in 2a is drawn at every size where it can appear. The text-field size counts all 221 key characters. The title and suggestion size counts the word list's characters.

It is an estimate, not a bound. It leaves out the multi-line field's 30 px size, labels shrunk to fit their key, and free text beyond the keyboard's characters.

| | 720p | 1080p | 1440p | 4K |
|---|---:|---:|---:|---:|
| B, DejaVu Sans only | 149,669 px (0.57 MiB) | 316,906 px (1.21 MiB) | 352,597 px (1.35 MiB) | 583,138 px (2.22 MiB) |
| A, Inter Regular + SemiBold | 145,148 px (0.55 MiB) | 299,163 px (1.14 MiB) | 340,339 px (1.30 MiB) | 548,577 px (2.09 MiB) |
| lbp3-recompiled's Segoe pair, for scale | 111,876 px (0.43 MiB) | 226,623 px (0.86 MiB) | 255,480 px (0.97 MiB) | 410,766 px (1.57 MiB) |

- **MiB means 4 bytes per pixel, held once on the CPU and once on the GPU.** Packing waste comes on top.
- **These glyphs alone need at least a 512×1024 texture at 1080p (2 MiB) and a 1024×1024 one at 4K (4 MiB).** The atlas grows 512×128, 512×256, 512×512, 512×1024, 1024×1024 and so on (`imgui_draw.cpp:4218-4222`). It is shared with whatever the menu has already baked.
- **The four options cost about the same.** The size differences come from the fonts' proportions (DejaVu wide, Segoe compact), not from coverage.
- **Going from 1080p to 4K less than doubles the cost,** because sizes above 36 px drop the 2× oversampling.

## 7. Side findings for the map

- **The English word list has 13 entries that are common English words spelt with Greek look-alike letters.** They are at `data/osk/words_en.txt` lines 8404, 9820, 14912, 21364, 21746, 23154, 23190, 23554, 23848, 24799, 24950, 27754 and 29690, all checked.
  - Twelve use Greek omicron U+03BF for `o` (`yοu` with count 3225, `tο`, `οf`, `dο`, `fοr`, `knοw`, `οn`, `nοt`, `nο`, `dοn`, `sο`, and `yου` with an upsilon too). One uses eta U+03B7 for `h` (`ηe`).
  - The file says it was adapted from hermitdave/FrequencyWords (`words_en.txt:2`). Whether these entries are in that source or came in when the list was built was not checked.
  - **Some can be suggested.** `Suggest` matches on a lower-cased prefix (`runtime/src/ui/osk_words.cpp:72-76`, `:275-299`), so after a Latin `y`, `yοu` is a candidate, ranked by its count below the real words. Whether one ever reaches the bar was not traced.
  - A font without Greek (Fredoka, Patrick Hand) would draw the Greek letter as `?`. DejaVu, Inter, Noto and Segoe have it.
  - The shipping ticket may want them filtered out when the list is copied.
- **Game-supplied text (title, placeholder, starting text) is in the game's language.** If the game can run in Japanese, Korean or Chinese, the only text font with CJK glyphs is the atlas's DejaVu Sans (options B and C, and E's fallback to B). It gets them only in the Windows build, when the overlay's own language is also zh, ja or ko (`bbport_overlay.cpp:3484-3488`).
  - Going by the code path, not run, that build merges up to four files on Windows and two under Proton (`msgothic.ttc` and `malgun.ttf`, Japanese and Korean forms), none under plain Wine.
  - The AppImage merges none.
  - Options A and D, and E on Windows, have no CJK merge.

## 8. Could not settle

- **The measured atlas size and first-open hitch in LBPPC.** Section 6 is an estimate from glyph boxes. The real texture size (shared with the menu's glyphs) and the rasterising time on the present thread, with frame generation on and at 4K, need a running keyboard. That belongs to the map's "prototype in the game first?" question.
- **Coverage of files not measured here:**
  - DejaVu Sans Bold 2.37 (option C) and the current Noto Sans 2.015 static instances (D): only an older 1.04 copy was measured.
  - Liberation Sans, which is Proton's `arial.ttf`.
  - ImGui's built-in fallback font, which is what lbp3-recompiled gets under Proton.

  None was downloaded. Measuring them needs the files.
- **Whether LBP3 passes CJK titles to the keyboard in LBPPC.** It depends on which game languages LBPPC lets players run, which this ticket didn't trace.
