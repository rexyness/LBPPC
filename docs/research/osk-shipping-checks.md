# Shipping and checking the on-screen keyboard in LBPPC

Research for rexyness/LBPPC#5 (map: rexyness/LBPPC#1). The question: how the on-screen keyboard ships in LBPPC's
package, and how it can be checked.

Sources, pinned:

- LBPPC at `e8e231a` (this branch's base, `main`).
- lbp3-recompiled at `0598ebb`. Every file cited from it is clean against that commit.
- lbp3-pc at `56671e6`, for `.scratch/lbp3-port/tools/t_m2v_osk.sh` and `m2_lib.sh` (both tracked and clean).
- One outside page: Creative Commons' list of compatible licences,
  https://creativecommons.org/share-your-work/licensing-considerations/compatible-licenses/

Nothing was built or run. Every claim below comes from reading the files named.

## The answer in short

- **The word list ships as a loose file, `data/osk/`, at the top of the package,** with `NOTICE.md` and
  `SCOWL-Copyright.txt` beside it, as lbp3-recompiled does. In LBPPC's layout (`bin/` in a release, `out/` in a checkout)
  the keyboard's own search (`<exe>/../data/osk`) finds it on Windows with no change. On Linux it finds nothing until
  the file name constant uses `/` instead of `\\`. Each of the two `package.sh` files needs about three lines.
  `NOTICE.md` and the list's own header both name a tool LBPPC doesn't have.
- **osktest:** its model and word-list half (lines 62-686) needs no window, no renderer and no GPU, only SDL3 for two
  small calls, so it can become a CI target now, like `input-map-test`. Its overlay and screenshot half uses an SDL
  renderer, which LBPPC's presenter doesn't have.
  That half follows whatever ticket #4 decides about drawing. As written, its shipped-word-list check would skip quietly
  in LBPPC, because it looks one folder above the test program.
- **Scripted check:** `BB_PAD_FILE` is the only route that can press every button LBPPC knows. Today, though, nothing
  but Cross and Circle reaches an open text box. Whether the d-pad, R2 and the rest reach the keyboard depends on ticket
  #2's wiring. No scripted route has ever reached Create mode in LBPPC.
- **A real choice for the human:** the earlier check proved the typed name by finding it in the log. The map has
  settled that logs never hold the typed text, so the check needs another pass test (options in section 3).

## 1. Third-party files: the word list and its notices

### How LBPPC ships notices today

- **Windows** (`packaging/windows/package.sh`):
  - It makes `licenses/` (`:43`) and copies one licence file per third party into it (`:85-95`): wepoll and
    cpp-httplib, then `packaging/windows/licenses/*.txt`, Fredoka, the in-game fonts, the online code's notice and the
    MSYS2 packages' licences.
  - The `*.txt` glob at `:87` skips the two `.md` files in `packaging/windows/licenses/`
    (`AMD-FSR-SDK-LICENSE.md`, `AMD-FSR-SDK-NOTICES.md`). The one `.md` notice that does ship is copied by name:
    `gpu/bbnet/SHADNET-PORT.md` goes in as `licenses/online-code-NOTICE.md` (`:91`).
  - `LICENSE` and `LICENSE-GPL-2.0` go in at the top (`:80`).
- **Linux** (`packaging/linux/package.sh`): the same pattern. It makes `licenses/` (`:35`), copies the licences
  (`:107-117`, the `.md` notice at `:111`) and puts `LICENSE` and `LICENSE-GPL-2.0` at the top (`:102`).
- **Fonts built into the game:** the in-game fonts are compiled in with `.incbin` (`gpu/shim/bbport_overlay.cpp:69,79`,
  `gpu/shim/lbp3_ui_style.cpp:20`). Their licence texts still ship in `licenses/` (Windows `:90`, Linux `:110`).
- **No summary file:** LBPPC has no licence summary like lbp3-recompiled's `tools/package/LICENSES.md`. The README's
  "Licence" section (`README.md:188-192`) says GPL-3.0-or-later, with some files GPL-2.0-or-later or MIT.
- **Missing files stop the package:** both scripts run with `set -euo pipefail` (Windows `:7`, Linux `:10`), so a
  `cp` of a missing file fails the build. That is the same guard lbp3-recompiled spells out:
  `make_package.ps1:49-51` throws when `data\osk\words_en.txt` is missing.

### How lbp3-recompiled ships the word list

- **The package:** it copies `words_en.txt`, `NOTICE.md` and `SCOWL-Copyright.txt` into `data\osk\` beside `lbp3.exe`
  (`tools/make_package.ps1:8,73-75`).
- **Licence notes:**
  - `tools/package/LICENSES.md:17-19` calls the list a separate data file read at run time, "not part of the programs".
  - `tools/package/CREDITS.md:31-32` credits FrequencyWords and SCOWL.
- **The files** (`data/osk/`):
  - `words_en.txt`: 30,003 lines, 408,806 bytes in a Windows checkout. git stores all three files with LF line ends
    (`git ls-files --eol`: `i/lf`).
  - Its own header (line 3) also says it is built by `tools/osk_wordlist.py`.
  - `NOTICE.md`: 41 lines.
  - `SCOWL-Copyright.txt`: 248 lines.
- **Line ends:** the loader trims `\r` (`runtime/src/ui/osk_words.cpp:31`). LBPPC has no `.gitattributes`, so a
  checkout's line ends don't matter.
- **How the keyboard finds the list** (`runtime/src/ui/osk_overlay.cpp:201-227`), in this order:
  1. `<exe folder>/data/osk/words_en.txt`
  2. `<exe folder>/../data/osk/words_en.txt`
  3. `data\osk\words_en.txt` relative to the working folder (`:212-215`)

  If none is found, it logs that and suggests learned words only.

### What that means in LBPPC's layout

- **Where the game program sits:**

  | Build | Program | Source |
  |---|---|---|
  | Windows release | `bin/LBPPC-Game.exe` | `packaging/windows/package.sh:47` |
  | AppImage | `opt/lbppc/bin/LBPPC-Game` | `packaging/linux/package.sh:38` |
  | Checkout | `out/LBPPC-Game(.exe)` | `build.sh:31,94`; `run.py:348-350` |

  So `data/osk/` at the package root, the AppImage's `opt/lbppc/` and the repo root is where step 2 looks in all
  three.
- **But on Linux the search finds nothing as written.** The file name is one constant, `"data\\osk\\words_en.txt"`
  (`osk_overlay.cpp:183`), used by all three steps (`:212-215`). On Linux a backslash is an ordinary character in a
  file name, not a folder separator, so no step finds `data/osk/words_en.txt` there. With `/` (which Windows also
  accepts) the search works in all three layouts. This belongs with the other Windows-only pieces in section 2.
- **The working-folder fallback:**
  - `run.py` starts the game in `DATA` (`run.py:546`). That is the install or repo folder unless `LBPPC_DATA_DIR` is
    set (`run.py:17-20`).
  - The AppImage sets `LBPPC_DATA_DIR` to `~/.local/share/LBPPC` (`packaging/linux/AppRun:9`), so step 3 misses
    there. Step 2 still finds the list.
  - `LBPPC_GAME_EXE` (`run.py:351-353`, development only) runs a build from elsewhere. Step 2 then misses, and step 3
    finds the repo's copy.
- **Updates:**
  - The Windows updater copies every top-level entry of the new release except the player's files (`KEEP`:
    `scripts/updater.py:51,250-271`), so a new `data/` folder arrives on update.
  - The AppImage is replaced whole (`scripts/updater.py:14-16`).
- **The local-path scan** reads only the folders listed at Windows `package.sh:111-113` and Linux `:129-131`. `data/`
  is not in either list. The word list holds no paths, but the scan would not see that folder unless it is added.
- **Naming:** "data folder" already means the player's files folder in LBPPC (`LBPPC_DATA_DIR`, `run.py:17-20`). A
  program folder named `data/` beside it is a possible source of confusion in docs; the code doesn't conflict.
- **Reports:** both kinds of report take only named files.
  - The launcher's report: logs, `lbppc.ini`, `input.ini`, `beta.env`, `launcher.json`
    (`launcher/lbppc_launcher.py:622-632`).
  - The in-game report: `report.txt` and `lbppc.ini` (`gpu/shim/bbport_bug_report.cpp:221-224`).

  So a learned-words file under `user/` stays out of reports unless someone adds it. This matches the map's settled
  rule.

### `NOTICE.md` was written for lbp3-recompiled

- **Line 10:** points at "`licenses\` in a package, `LICENSE` in the source" for the GPL. That holds in LBPPC: it has
  `licenses/` and `LICENSE`, and LBPPC is GPL-3.0-or-later (`README.md:190`). The backslash is Windows-only, and the
  AppImage also ships the notice.
- **Line 21:** says "`tools/osk_wordlist.py` in the port's source builds it". LBPPC has no such file. The tool is 199
  lines and standard-library Python, and it pins its inputs (`tools/osk_wordlist.py:1-24`). `words_en.txt`'s own
  header names the same tool (its line 3).
- **Line 33:** says `SCOWL-Copyright.txt` is "beside this file". That stays true only if both files go into the same
  folder.

### The licence posture of a loose file versus a built-in one

- **Creative Commons' list:** it names GPLv3 as compatible with CC BY-SA 4.0 since 8 October 2015, in one direction
  only. Contributions to an adaptation of BY-SA material may be released under GPLv3; the reverse is not allowed.
  (This summarises the CC page linked above. It is not legal advice.)
- **lbp3-recompiled's choice:** it kept the list out of its programs on purpose (`LICENSES.md:18-19`).

### Choices in this area

- **Loose file or `.incbin`.**
  - The design is a loose file (`osk_overlay.cpp:183,201-227`).
  - Compiling the list in, as LBPPC does its fonts, removes a file that can go missing. In exchange it puts CC BY-SA
    material inside the GPL program, which lbp3-recompiled avoided. Its notice would then have to ship from
    `licenses/`, and the keyboard's file search would be replaced.
  - **Not a choice for the human:** the design already settles it as a loose file.
- **`NOTICE.md` line 21.**
  - Option A: copy `tools/osk_wordlist.py` into LBPPC's `tools/`. This fits the map's "copied, not shared" decision,
    and the notice stays true.
  - Option B: reword the line to point at lbp3-recompiled's repository. The notice then points outside LBPPC, and the
    word list's own header (its line 3, which says "don't edit by hand") still names the missing tool. That tips it
    towards A.
  - Either is cheap; **not a choice for the human**.

### What the build issue has to do (from the above)

1. Add `data/osk/words_en.txt`, `NOTICE.md` and `SCOWL-Copyright.txt` at the repo root.
2. `packaging/windows/package.sh`: `mkdir -p "$dest/data/osk"`, copy the three files, and add `"$dest/data"` to the
   scanned text list (`:112`).
3. `packaging/linux/package.sh`: the same into `$dest/data/osk`, and the scan list (`:130`).
   Optionally, assert the file exists in the AppImage check step (`.github/workflows/linux-appimage.yml:141-157`).
4. `README.md` "Licence" section: one line saying the word list is CC BY-SA 4.0 (see `data/osk/NOTICE.md`).
5. `NOTICE.md` line 21 and the word list's header line 3, as chosen above.
6. The word list's name in the keyboard code with `/`, not `\\` (`osk_overlay.cpp:183`), so Linux finds it.
7. `docs/release-checklist.md`: an item that the unzipped package has `data/osk/` and that the keyboard's log line says
   it loaded 30,000 words. The keyboard prints the count and path to the log (`osk_overlay.cpp:222-223`), and
   `run.py`'s log scrubber replaces the Windows home folder and user name in it (`scripts/log_privacy.py:5-6`).

## 2. Automated checks: where osktest goes

### How LBPPC builds and runs tests today

- **C tests:**
  - Built and run by `bash build.sh --test` on Linux only (`build.sh:98-134`). On Windows, `build.sh` exits before
    the test step (`:7-34`).
  - The Linux AppImage workflow runs them (`.github/workflows/linux-appimage.yml:168-169`).
  - `docs/input-research.md:131-133` says the same: no test step on Windows.
- **C++ tests:**
  - Each is an `EXCLUDE_FROM_ALL` target in `gpu/CMakeLists.txt`, for example `pad-use-test` (`:511-515`, "No SDL,
    no GPU").
  - They are built with `ninja -C out/gpu <target>`, written to `out/gpu/<target>(.exe)`, and pass or fail by exit
    code.
  - Most use `<cassert>` with `-UNDEBUG` (`tests/test_pad_use.cpp:6`, `gpu/CMakeLists.txt:515`).
- **CI:**
  - The Windows workflow builds and runs an **explicit list** of C++ targets (`.github/workflows/windows-ci.yml:54-67`),
    "the tests that need neither the game nor a GPU" (`:1-3`).
  - A new target runs in CI only once it is added to that list.
  - The Linux workflow runs no C++ target.
  - Python tests are explicit lists too (`windows-ci.yml:82-86,105-109`).
- **A precedent for drawing off screen:** `menu-preview` (`gpu/CMakeLists.txt:561-571`,
  `gpu/tools/menu_preview.cpp:1-21`).
  - It lays out the in-game menu with ImGui off screen and rasterises ImGui's draw lists on the CPU
    (`menu_preview.cpp:44,113`). With a folder argument it writes PNGs with miniz (`:180`). It needs no window and no
    GPU.
  - It also walks every page with the controller.
  - With no folder it runs the checks only, and it is in the CI list (`windows-ci.yml:61`).

### What osktest is made of

`runtime/tests/osktest.cpp` (1,446 lines) has four parts:

| Lines | Part | Needs |
|---|---|---|
| 62-686 | Tables, text, navigation, modes, repeater, word list, shipped list, prediction bar | SDL3 for two small calls; no window, renderer or GPU (below) |
| 687-1243 | Overlay checks | A hidden SDL window and an `SDL_Renderer` (`:1034-1035`) |
| 1244-1367 | `--shot` | The same renderer |
| 1369-1424 | `--manual` | A visible window, by hand |

- **The keyboard model and the suggestion engine are free of SDL, ImGui and Windows:** `osk_model.h:8-13` and
  `osk_words.h:19-24` include only standard headers. `osk_model.cpp` and `osk_words.cpp` include only those and each
  other (`osk_model.cpp:1-12`, `osk_words.cpp:1-8`).
- **The test's model half is nearly free of them:** only `ShippedListChecks` calls SDL, `SDL_GetBasePath` and
  `SDL_GetTicksNS` (`osktest.cpp:522,531,534`). That half needs SDL3 linked, as `input-map-test` does
  (`gpu/CMakeLists.txt:589-593`), or those two calls replaced. It needs no window, renderer or GPU.
- **The overlay half fails without a renderer:** the overlay attaches to `(SDL_Window*, SDL_Renderer*)`
  (`osk_overlay.h:64`, forwarded to lbp3-recompiled's overlay host at `osk_overlay.cpp:1025`). With no renderer the
  overlay checks fail outright (`osktest.cpp:1036-1039`).
- **How the screenshots are made:** `--shot` draws into an SDL render target, reads it back and saves PNGs
  (`osktest.cpp:1310-1350`).
- **Exit codes:** osktest counts its own checks and exits 0 or 1 (`:38-49,1426-1445`), which fits CI's run step
  (`windows-ci.yml:65`).
- **LBPPC draws its overlay differently:**
  - It uses ImGui with the Vulkan backend (`gpu/CMakeLists.txt:292-296`) inside the present pass
    (`vk_presenter.cpp:1395-1396`). It has no SDL renderer.
  - Its ImGui submodule (`f1cc2ae`, version 1.92.9b, checked on GitHub) does include `imgui_impl_sdl3` and
    `imgui_impl_sdlrenderer3`. lbp3-recompiled builds its keyboard with ImGui 1.93.0 WIP and those two backends
    (`runtime/CMakeLists.txt:26-37`).
  - Which backend LBPPC's keyboard draws with is ticket #4's question.
- **Windows-only pieces:**
  - In osktest: `<windows.h>` (`:25`), `GetCurrentProcessId` (`:947`), a backslash in the PNG path (`:1349`).
  - In the overlay: `_stricmp` (`osk_overlay.cpp:194`) and backslash paths (`:79,182,183`). The one at `:183` is the
    word list's name, so on Linux the list is never found until it changes (section 1).
  - LBPPC also builds on Linux with gcc (`build.sh:36-95`, the AppImage workflow).
- **The shipped-list checks would skip quietly in LBPPC:**
  - Both look one folder above the test program: `ShippedListChecks` (`osktest.cpp:519-527`) and the overlay's own
    search (`:1009-1025`).
  - LBPPC's test programs live in `out/gpu/` (`windows-ci.yml:65`), so "one folder up" is `out/`.
  - The check that the list holds 30,000 words (`:536`) and the overlay's search would print "skipped" and pass.
    Pointing them two folders up, or passing the path, fixes it.
- **Not verified:** whether `SDL_CreateRenderer` works on GitHub's `windows-latest` runner. The CI's stated rule is no
  GPU (`windows-ci.yml:1-3`).

### Choice in this area: osktest whole or split

- **Split.**
  - One target for lines 62-686, with the word-list path fixed: portable, linked with SDL3 and nothing else, no
    window and no GPU, so it joins the CI list at once, like `input-map-test`.
  - The overlay checks and `--shot` move with ticket #4's drawing decision. If the keyboard draws with LBPPC's Vulkan
    ImGui, `menu-preview`'s CPU rasteriser is the in-repo way to get PNGs without a GPU.
  - Cost: two targets, and the overlay half is rewritten anyway.
- **Whole.**
  - One `osktest` as in lbp3-recompiled. This only works unchanged if LBPPC's keyboard keeps an SDL renderer.
  - Cost: the risk that CI has no renderer, and the Windows-only code has to be fixed before it builds on Linux.
- **Not a choice for the human:** the answer follows from ticket #4.

## 3. The scripted in-game check

### The routes LBPPC has

- **`BB_PAD_FILE`** (the "test pad"; `src/runtime_pad.c:1393-1450`):
  - A file of tokens that are held while listed: every button, the sticks (`lx= ly= rx= ry=`), tilt and finger.
  - It is re-read when it changes, at most every 20 ms (`:1407-1409`).
  - On Windows, "changed" means a different whole-second time stamp **or** a different size (`:1412-1415`). Two
    rewrites of the same length within one second are missed. A press then an empty file always differ in size, so
    press-and-release sequences work.
- **`BB_PAD_RECORD` / `BB_PAD_REPLAY`** (`:1451-1522`):
  - A recording of timed samples, one line each: `ms buttons lx ly rx ry l2 r2`. It is started by the token `replay`
    in `BB_PAD_FILE`.
  - A script can write such a file itself to get exact hold times.
- **Where those two take effect:**
  - `sample()` returns early whenever the overlay has the input (`:1564`), before the pad file and the replay are
    applied (`:1570-1573`).
  - The overlay has the input while the text box is up (`gpu/shim/bbport_overlay.cpp:3743-3745`; set by
    `SetTextEntry`, `:3763-3767`).
  - In that state `dialog_buttons` reads the pad file's buttons, but turns only Cross and Circle into accept and cancel
    (`runtime_pad.c:1550-1559`). The replay is never applied there.
  - The in-game menu takes SDL controller events (`bbport_overlay.cpp:3597-3622`), which the pad file doesn't create.
  - **So today, no scripted press except Cross or Circle reaches anything drawn over the game.** For the keyboard,
    `BB_PAD_FILE` works only if ticket #2 routes the keyboard's pad reading through `runtime_pad.c`'s injection.
  - A precedent for that: `runtime_pad_freecam_read` (`:1642-1671`) merges player 1's controller with the pad file's
    buttons and sticks, for the free camera.
  - lbp3-recompiled's keyboard reads `input::Read(0)` (`osk_testing.h:15`).
- **`LBPPC_TEST_VPADS`** (`runtime_pad.c:206-262`):
  - SDL virtual controllers, so they send real SDL events.
  - They have only Start, Guide, Cross, Circle, Square and Triangle (`:222-225`): no d-pad, no shoulders, no sticks.
    They cannot type on the keyboard.
- **`LBPPC_MENU_FILE`** (`gpu/shim/window.cpp:43-133`):
  - Menu commands, lbppc.ini lines, teleport, free camera and mouse commands.
  - `key_press=<SDL key name>` pushes a key press (`:105-118`). That is the PC keyboard, not the controller, so it
    can't meet "typed with controller presses".
  - It is the nearest thing LBPPC has to lbp3-recompiled's remote commands.
- **No remote-input queue:**
  - lbp3-recompiled's `LBP3_REMOTE_INPUT` (`runtime/src/input/gamepad_sdl.cpp:384-395`) queues timed presses from
    `analysis\input_cmd.txt`. It also has an `ime <text>` line that answers a dialog.
  - LBPPC's alias table doesn't list it, so the name would map to `LBPPC_REMOTE_INPUT` (`scripts/lbp3_env_aliases.py:1-3`),
    and nothing in LBPPC reads that.
- **`BB_IME_TEXT`** (`src/runtime_services.c:490-491`): answers the game's dialog with a fixed text and shows
  nothing. It skips the keyboard entirely, so it can't be the check.
- **Pictures:**
  - `BB_FRAME_DUMP_TRIGGER` dumps the frame in `Presenter::PrepareFrame` (`vk_presenter.cpp:561-580,651-657,756-780`).
  - The overlay draws later, in `PresentImage` (`:1246,1395-1396`), and the bug report's picture is taken before
    the overlay draws too (`:1340-1341`).
  - So frame dumps never show the keyboard. They do show the game's own screens, such as the name the game displays
    after a confirm.
  - The earlier check took desktop captures instead (`m2_lib.sh:16`).
- **Keeping test runs apart from the player's files:**
  - `LBPPC_USER_DIR` puts saves elsewhere (`run.py:356-357`).
  - `LBPPC_DATA_DIR` moves `lbppc.ini` and the rest (`run.py:17-20`). The G1 runs used it, for example
    `LBPPC_DATA_DIR=out/m-r11-data` (`docs/merge/G1-NOTES.md:1055`).
- **No driver script in git:**
  - The merge runs drove the game with `out/tools/mdrive.py`, `ldrive.py` and `batch.py`, which are not in git
    (`docs/merge/G1-NOTES.md:199,599,1055`). `docs/input-research.md:129-130` says the same of `out/tiltplay.sh`.
  - `out/` is ignored (`.gitignore:21`).

### Reaching a level-name field

- **In LBPPC:** no scripted route has ever reached Create mode. Community levels and Create mode "are not reachable
  offline by script" (`docs/merge/G1-NOTES.md:218-221`), and "Create mode was not driven by a route (no route reaches
  it)" (`:957`).
- **A manual test that names a level:** `docs/support/BUGS.md:322-323` (the Pop-it Academy tube, "once the player names
  the level").
- **The earlier check** (`t_m2v_osk.sh`, lbp3-pc `56671e6`):
  - Restore a baseline save (`:27`) and start the game with remote input (`:35-41`).
  - Pod, then Square, then a level (`:66-67`). The pause menu, Up three times, Cross ("Edit Details"), then Right to
    the name field (`:51-53`).
  - Open the field with Cross (`:55-60`). Clear the prefill with Square (`:78`). Type "osk ok" with d-pad moves and
    Cross from `q`, with Triangle for the space (`:79-90`). Confirm with R2 (`:92`).
  - Pass: the log line `[ime] dialog confirmed: "osk ok"` (`:93`).
  - Part 2 checks that Circle cancels and the name is kept (`:98-111`). Every press is held 100 ms with 80 ms between
    (`:15,49`).
  - lbp3-recompiled's newer copy also sets `LBP3_OSK_PLAIN=1` (no suggestions, nothing remembered) and ignores real
    controllers (`lbp3-recompiled/.scratch/lbp3-port/tools/t_m2v_osk.sh:39`).
  - Whether the same presses reach the same field in LBPPC, from which save, is **not settled**. It needs a launch.

### The real choice: how the check knows the right name was typed

- **Why it is a choice:**
  - The earlier check read the typed text from the log (`t_m2v_osk.sh:59,93`). lbp3-recompiled's dialog logs it
    on open and on confirm (`runtime/src/hle/ime_dialog.cpp:523,573`), and LBPPC's text box logs it today
    (`src/runtime_services.c:479`).
  - The map has settled that **logs record which field opened and how long the answer was, never the typed text.**
  - So the check needs another pass test. These are the options found, with what each costs.
- **A. Length in the log, and a look at the game's own screen.**
  - The log says a 6-character answer was confirmed. A frame dump (it shows the game, not the keyboard) of the
    Edit Details screen shows the name, and a person or agent looks at it.
  - Cost: the exact text is not checked automatically ("osk ok" and "osk ko" both pass the log test).
  - Needs nothing new.
- **B. A test-only switch that logs the confirmed text,** off by default, like lbp3-recompiled's test-only
  `LBP3_OSK_PLAIN`.
  - Exact and automatic.
  - Cost: an exception to the settled rule. The switch joins the "off by default" items of
    `docs/release-checklist.md:5-9`. A tester who turns it on puts Text Chat messages into logs, and logs go into
    reports (`launcher/lbppc_launcher.py:622-624`).
- **C. A test-only expected text.**
  - For example, `LBPPC_OSK_EXPECT=<text>` in the environment: the runtime logs only "matches: yes/no".
  - Exact and automatic, and no typed text reaches the log.
  - Cost: a small test-only path in the runtime, and the expected text is set by the script.
- **D. A digest (hash) of the answer in the log.**
  - Automatic, no switch.
  - Cost: short answers, such as chat messages, can be guessed back from a digest, so the rule is only half kept.
- **E. Read the name back from the level's save.**
  - Cost: parsing LittleBigPlanet's save files, far more work than the check itself.

This needs the human: it is about how far the "never the typed text" rule bends for tests.

## 4. What relies on today's text box

The map has settled three changes: the keyboard replaces the text box, Cross no longer accepts, and an empty field no
longer opens with the player name. Each item below is touched by them:

- **`src/runtime_services.c:481-497` (`ime_init`):**
  - The `BB_IME_TEXT` preset (`:490-491`).
  - The player-name prefill (`:492-494`), taken from `BB_USER_NAME`, then the shadNet name, then "Player"
    (`:81-87`).
  - The "keyboard Enter or Cross accepts" log line (`:496`).
- **`ime_complete`** logs the typed text (`:476-480`).
- **`BB_IME_TEXT` is used by nothing in git.** It appears only in its own reader (`runtime_services.c:490`) and the
  LBP3 alias tables (`src/lbp3_env_aliases.inc:53`, `scripts/lbp3_env_aliases.py:55`). No test, script, workflow or
  launcher code sets it. Scratch scripts in `out/` may; they are not in git.
- **`src/runtime_pad.c:1544-1559` (`dialog_buttons`):** Cross accepts and Circle cancels, from any controller, the
  keyboard bindings or the test pad (#19, shipped in 0.1.4: `docs/releases/0.1.4.md:44-45`). On the keyboard, Cross
  presses a key and R2 is done (`osk_overlay.h:10-12`), so this must change.
- **The text box's own code:**
  - `gpu/bbgpu.h:40-43` and `gpu/lbp3gpu.h:21-24` (`bbgpu_text_input_*`).
  - `gpu/shim/bbgpu.cpp:443-462`.
  - `gpu/shim/sdl_window.h:52-57` and `gpu/shim/window.cpp:469-496,503-516` (the typing and the title bar).
  - `gpu/shim/bbport_overlay.cpp:2903` (`TextEntryBox`), `:3743-3745,3763-3767`.
  - `gpu/shim/bbport_overlay.h:71-73`.
- **`tests/test_pad.c:30-32`:** stubs `runtime_ime_running` and `bbgpu_text_input_finish`, because it compiles
  `runtime_pad.c` itself (`:4`).
  - `tests/test_pad_triggers.c` compiles the same file (`:4`) without those stubs.
  - Both are built by `build.sh --test` on Linux (`build.sh:99-102`). If `dialog_buttons` calls something new, both
    must still link.
- **No automated check types into the text box today.** No C++ target in the CI list and no Python test touches the
  dialog (`windows-ci.yml:57-61,84`). The only test that names a level is the manual one in
  `docs/support/BUGS.md:322-323`.
- **Shipped player docs:** `docs/online.md` and `docs/troubleshooting.md` (`package.sh:84`) say nothing about the text
  box. The 0.1.4 release notes describe the old behaviour, but they are history and do not ship.

## Could not settle

- **The route to a level-name field in LBPPC,** and the save it starts from. LBPPC has never reached Create mode by
  script, and this ticket could not launch the game.
- **Whether an SDL renderer can be created on GitHub's `windows-latest` runner.** This only matters if osktest stays
  whole on an SDL renderer.
- **The Text Chat check** is the human's, and was not looked into.

## Settled here for the spec (no human needed)

- `data/osk/` (three files) at the repo root. It is copied into both packages next to `bin/`, its folder is added to
  both path scans, and it gets a README licence line and a release-checklist item.
- The word list stays a loose file, as designed. `NOTICE.md` line 21 and the list's header line 3 name
  `tools/osk_wordlist.py`; copying the tool keeps both true (rewording works too, but leaves the header stale).
- The keyboard looks the list up with `/` in its name, not `\\` (`osk_overlay.cpp:183`), or Linux never finds it.
- osktest's model half becomes a portable CI target now (SDL3 linked, no window, no GPU), with the word-list path
  pointed at the repo root. Its overlay half follows ticket #4.
- For ticket #2: the keyboard's pad reading must include `BB_PAD_FILE` (and ideally the replay), or the scripted
  check needs a new input route. With either, the scripted check also has to be committed. Today no driver script is
  in git.
- The text box's dependents listed in section 4 change with the keyboard. Nothing in git depends on `BB_IME_TEXT`.
