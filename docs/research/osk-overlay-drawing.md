# Drawing the on-screen keyboard inside LBPPC's overlay

Research for [rexyness/LBPPC#4](https://github.com/rexyness/LBPPC/issues/4), a ticket on the map [#1](https://github.com/rexyness/LBPPC/issues/1). It asks what has to change for lbp3-recompiled's PS4-style keyboard to be drawn by LBPPC's overlay (`BbOverlay`). It names the seams and the risks. How to wire them is decided in "How the on-screen keyboard is wired into LBPPC" (#6).

Sources, read at these commits (line numbers drift):

- **LBPPC** `e8e231a` (this branch's base).
- **lbp3-recompiled** `0598ebb` (`D:\Recomps\lbp3-recompiled`).
- **Dear ImGui:** LBPPC builds `gpu/third_party/imgui` (`gpu/CMakeLists.txt:292-297`), a submodule of ocornut/imgui (`.gitmodules:4-6`) pinned at `f1cc2ae`, version 1.92.9b (`imgui.h:32-33`). The ImGui files were read from a checkout of that same commit, because this branch's worktree has the submodule empty. lbp3-recompiled builds shadPS4's copy, 1.93.0 WIP (`third_party/shadPS4/externals/imgui/imgui.h:32-33`). The keyboard calls only draw-list, font and IO functions, and 1.92.9b has them (`ClearInputMouse` `imgui.h:2571`, `IsMousePosValid` `:1116`, `CalcTextSizeA` `:3963`, `ImDrawFlags_Closed` `:3300`).

Paths starting `ui/` or `video/` are in lbp3-recompiled's `runtime/src/`. All other paths are LBPPC's.

## Short answer

The keyboard's model and word engine come over unchanged. They use neither SDL nor ImGui (`ui/osk_model.h:8-13` and `ui/osk_words.h:19-21` include only the standard library). What changes is its host, `ui/overlay.cpp`, and the SDL calls inside `ui/osk_overlay.cpp`.

In lbp3-recompiled one presenter thread pumps the window's events, reads the pad, draws and presents, once per vblank whether or not the game sent a new frame (`video/presenter.cpp:299-300`, `:322-327`, `:400-401`). LBPPC splits that work across three threads:

- **The window thread** takes the events.
- **The present thread** draws, and only when an image is presented.
- **The game's threads** read the pad and ask for the answer.

So the work splits into four parts:

- **Rehome the keyboard's SDL calls.** Text input on/off, keyboard state and the pad read move to the thread that owns each one.
- **Guard its state with `imgui_mutex`.** This is how LBPPC already shares the menu between the window thread and the present thread.
- **Change two orders.** The window thread's event order has to change, and so does the draw order, because today's text box swallows Insert and lets L3+R3 through, which is the opposite of what the map settled. The keyboard also draws on ImGui's foreground list, which sits above LBPPC's menu windows.
- **Widen the answer path.** It is a 512-byte UTF-8 poll today.

**Frame generation is not a risk to the picture.** The overlay is drawn into the swapchain image after generation, on every presented image: generated frames, 60 fps extra frames and the game's own. The keyboard is never an input to frame generation, so it cannot smear. The real frame-rate risk is the other way round: LBPPC redraws nothing unless something presents.

## What the keyboard expects of its host (lbp3-recompiled)

- **One thread.** `Attach`, `HandleEvent` and `Draw` run on the presenter thread, and so does every ImGui call. `Show`, `Close` and `Visible` may come from any thread. The answer callback runs on the presenter thread and must not call game code (`ui/osk_overlay.h:6-8`, `:47-50`).
- **The host owns ImGui.** `ui/overlay.cpp` creates one context on the SDL renderer with the SDL3 platform backend (`:84-93`). It keeps ImGui away from the pad (`:95`) and from IME placement (`:97`), and loads Segoe UI and Segoe UI Semibold, each merged with Segoe UI Symbol (`:99-107`).
- **The host stacks layers.** Each layer has the hooks `Wanted`, `Sync`, `Poll`, `Event`, `Frame` and `Reset` (`ui/overlay_layers.h:34-46`). The host:
  - polls the in-game menu's L3+R3 on every present (`ui/overlay.cpp:170-174`);
  - routes Insert first, then events to the newest layer only (`:142-166`);
  - polls each layer's pad (`:182-185`);
  - draws the dim once and then the layers oldest first, dimming each layer under the top one once more (`:194-213`).

  Everything is drawn on the foreground draw list (`:194`, `ui/osk_overlay.cpp:924`). The keyboard leaves the dim to the host (`ui/osk_overlay.cpp:927`), and the dim is black at alpha 96 (`ui/overlay_layers.h:30`).
- **SDL calls inside the keyboard layer:**
  - `SDL_StartTextInput` and `SDL_StopTextInput` when a keyboard comes up or goes (`ui/osk_overlay.cpp:376`, `:332`);
  - `SDL_GetKeyboardState`, to ignore Enter or Esc still held (`:353-355`);
  - `SDL_GetTicks` as the clock (`:68`);
  - `SDL_GetBasePath`, to find the word list (`:210`).

  The pad comes from `input::Read(0, ...)` (`:321-327`). The host's `ReleaseMouse` calls `SDL_CaptureMouse(false)` (`ui/overlay.cpp:118-121`).
- **Its per-frame logic is time-based.** It has its own clock: a 530 ms caret blink, and right-stick movement at 900 px/s × scale, with a frame step clamped to 50 ms (`ui/osk_overlay.cpp:70-75`, `:1113-1121`). Key repeat goes by time too (`Repeater`, `:467-470`). So the logic does not care how often it runs.
- **Mouse.** It reads `io.MousePos`, `IsMouseClicked` and `IsMouseDown` inside the ImGui frame, and only when it is the top layer (`:1126-1144`). A click acts on the press, not the release (`:1131`).
- **File I/O on its thread:**
  - the 400 KB, 30,003-line English word list (`data/osk/words_en.txt`), read on the first keyboard that suggests (`:203-237`, `:366-368`);
  - `user\config\learned_words.txt`, written on every confirm that taught a word (`:405-406`);
  - `keyboard.ini`, written when a moved keyboard closes (`:331`, `:168-178`).

## What LBPPC's overlay is

| Work | Thread | Where |
|---|---|---|
| SDL events, `SDL_StartTextInput` / `SDL_StopTextInput` | window thread `bb:window`: `PollEvents` in a loop with `SDL_Delay(1)` | `gpu/shim/bbgpu.cpp:314-328`; `window.cpp:501` ("must be toggled from the window thread") |
| `BbOverlay::HandleEvent`, `UpdateTextInput`, `SetTextEntry` | window thread, under `imgui_mutex` | `bbport_overlay.cpp:3564-3565`, `:3549-3553`, `:3763-3764` |
| `BbOverlay::Init` | the presenter, once | `vk_presenter.cpp:184-187`; `bbport_overlay.h:22` |
| `NotePresent`, `Render` | present thread `bb:Present`, the swap thread (or the vblank thread with `BB_PRESENT_THREAD=0`); `Render` holds `imgui_mutex` for the whole ImGui frame | `driver.cpp:180-185`, `:188-219`; `vk_presenter.cpp:1364-1396`; `bbport_overlay.cpp:3858` |
| The pad | game thread (`scePadRead`), under `runtime_pad.c`'s `lock` | `runtime_pad.c:1753-1768` |
| The text dialog (`ime_init`, `ime_status`) | game thread | `runtime_services.c:481-508` |

Beyond the threads, three things set LBPPC's overlay apart:

- **No platform backend.** `BackendPlatformName` is `"lbppc"`, and `HandleEvent` feeds keys, buttons, the mouse and text into ImGui by hand (`bbport_overlay.cpp:3460-3464`, `:3577-3663`). The mouse is fed in pixels (`PixelDensity`, `:444-448`, `:3637-3638`), and the ImGui display is the swapchain extent (`:3860`).
- **ImGui navigation is on** (`NavEnableKeyboard | NavEnableGamepad`, `:3462-3463`), but keys and the pad reach ImGui only while the menu is open (`:3586-3588`, `:3616-3618`).
- **The menu is made of real ImGui windows** (`bbport_overlay.cpp:2392`; the sheet layout's `###settings`, `bbport_menu_sheet.cpp:247`). So are the counter, the notices, the text box, the invitation and the save list (`bbport_overlay.cpp:1662`, `:1809`, `:2911`, `:2937`, `:3187`, `:3418`). Nothing in the overlay draws on the foreground or background draw list.

**Today's text box, end to end:**

1. `ime_init` turns the UTF-16 prefill and title into 512-byte and 256-byte UTF-8 strings, falls back to the player's name for an empty field, and calls `bbgpu_text_input_begin` (`runtime_services.c:487-495`).
2. That sets `text_requested` (`window.cpp:469-475`). The window thread starts SDL text input on its next pass (`:500-506`).
3. Typing edits a `std::string` on the window thread (`:641-656`). Each change goes to the title bar and to the box through `SetTextEntry` (`:491-496`).
4. The box itself is a display-only ImGui window (`bbport_overlay.cpp:2903-2924`).
5. Cross or Circle end it from two places: SDL button events on the window thread (`window.cpp:657-667`), and `dialog_buttons` on the game's pad thread (`runtime_pad.c:1549-1559`, `:1564`).
6. `ime_status` polls the answer through `bbgpu_text_input_poll` (`runtime_services.c:501-508`; `bbgpu.cpp:453-463`).

## Findings, by the ticket's questions

### 1. Threads

**Events.** Window events arrive on the window thread. The keyboard's `Event` (typing, Backspace, arrows, Enter, Esc) can run inside `BbOverlay::HandleEvent` under `imgui_mutex`, as the menu's event handling does. Its state is then shared with the present thread under the same lock.

Today's order in `PollEvents` blocks that. The text dialog's branch runs before the invitation branch and before `BbOverlay::HandleEvent`, and takes every key-down (`window.cpp:641-656`, then `:668-681`). Its replacement has to sit inside or after `HandleEvent`, after the menu key (see §6).

Three things run ahead of anything the keyboard could do:

- **The mouse-mode toggle (F7) and input.ini reload (F8)** come before everything (`window.cpp:585-600`). Both are rebindable (`runtime_input_config.c:442-443`, defaults `:529-530`), so a player who binds a letter loses that letter for typing.
- **The invitation branch** answers on Enter, Esc, Cross or Circle whenever `!text_active` (`window.cpp:668-677`). Once `text_active` no longer exists, it needs a "keyboard up" guard, or it takes the keyboard's Enter.
- **The Create-mouse observer** sees every event (`window.cpp:678`). See §7.

**The controller.** In lbp3-recompiled the keyboard reads the pad itself on the presenter thread (`ui/osk_overlay.cpp:321-327`). LBPPC has no pad read on the present thread. There are three possible sources:

- **(A) The game's pad thread.** `runtime_pad.c` already samples player 1's controller for the dialog while the overlay holds the input:
  - It bypasses the neutral-input rule (`sampling_for_dialog`, `runtime_pad.c:1282-1295`). It also bypasses the background-input rule (`:1295`).
  - It leaves out the keyboard and the captured mouse (`:1304-1307`), so typing never presses pad buttons.
  - It goes through `input.ini`'s mapping (`map_controls`, `:1316`) and the scripted `BB_PAD_FILE` injection (`dialog_buttons` ORs `injected.buttons`, `:1554-1555`).

  So the map's scripted in-game check, which types a level name with controller presses, would reach the keyboard. The source lags by the game's pad-read cadence, and only player 1 is sampled: `sample_local` (players 2-4) returns before any mapping while the overlay captures (`:1608`). The dialog's `user` is not read today (`ImeParam`, `runtime_services.c:445-449`).
- **(B) The present thread reads SDL itself.** There is precedent for SDL gamepad calls off the window thread: the game thread calls `SDL_UpdateGamepads` (`runtime_pad.c:1290-1293`). But this source skips `input.ini`, the Players page and `BB_PAD_FILE`.
- **(C) Window-thread SDL events.** This is how the menu gets the pad (`bbport_overlay.cpp:3597-3623`). L2 and R2 are trigger axes in SDL (the window thread sees them only as `SDL_EVENT_GAMEPAD_AXIS_MOTION`, `window.cpp:574-581`), and `HandleEvent` ignores axes (`bbport_overlay.cpp:3661-3662`). Remapping and injection are skipped too.

Two cautions for (A):

- **Lock order.** `sample()` runs under `runtime_pad.c`'s `lock` (`:1766-1769`), and `Render` holds `imgui_mutex`. A snapshot handed between them needs its own small lock or atomics, never one of the two big locks.
- **Stale snapshots.** A snapshot is only as fresh as the game's last pad read. If the game stopped reading while the keyboard is up, a held button would look held for ever, and the keyboard's key repeat would keep repeating it. A timestamp on the snapshot, read as "released" when old, closes that.

**Drawing.** Drawing happens in `BbOverlay::Render` on the present thread (`bbport_overlay.cpp:3850-3937`), so the keyboard's `Frame` belongs there. `Render` runs only when `Visible()` is true (`:3674-3679`, `vk_presenter.cpp:1366`, `:1395-1396`), so `Visible()` must include the keyboard.

It also runs only when something is presented. The vblank loop redraws the last frame only while the guest is paused (`driver.cpp:924-927`) or when `ImGui::Core::MustKeepDrawing()` says so (`:961-968`), and LBPPC's shim returns false for that (`gpu/shim/imgui/renderer/imgui_core.h:10`). A minimised window presents nothing (`vk_presenter.cpp:961-966`).

If the keyboard's logic (pad poll, answer) runs in `Render` as it does in lbp3-recompiled (`ui/overlay.cpp:182-185`), the keyboard is frozen and unanswerable whenever the game stops flipping. Today's box can at least be answered blind, because its input lives on the window thread.

**The answer back to `ime_status`.** lbp3-recompiled answers through a callback on the presenter thread (`ui/osk_overlay.h:47-50`; `Finish`, `ui/osk_overlay.cpp:399-424`). LBPPC's game side polls instead (`ime_status`, `runtime_services.c:501-508`), so the callback only has to store the state and the text. It must not call game code, which already matches the keyboard's rule.

Where the answer path falls short:

- **Size.** `ime_status` polls into a 512-byte UTF-8 buffer (`runtime_services.c:503-505`; `bbgpu.cpp:453-463`), and `ime_init` cuts the prefill to 511 bytes (`:487-488`). The keyboard allows up to 2048 UTF-16 units (`ui/osk_overlay.h:36`, clamped in `Show` `ui/osk_overlay.cpp:1003`).
- **Fields.** `bbgpu_text_input_begin(initial, prompt)` (`bbgpu.cpp:443-447`) carries only two of the keyboard's `Request` fields (`ui/osk_overlay.h:32-40`). Placeholder, `maxLength`, multiline, password, the enter label and the dialog's `user` are all present in `ImeParam` (`runtime_services.c:445-449`) but never passed on.
- **No close.** `sceImeDialogAbort` and `sceImeDialogTerm` both map to `ime_term`, which clears the runtime's state and never takes the box down (`runtime_services.c:514`, `:682-683`). The keyboard's `Close` (`ui/osk_overlay.cpp:1014-1020`) has no caller to map to yet.
- **The late answer.** A close that races the player's answer is already handled by the keyboard's id check (`:409-416`). The game side has to ignore a state left over from an aborted keyboard. Today a new `BeginTextInput` resets it (`window.cpp:473`).

### 2. Sharing one ImGui context with the in-game menu

- **The keyboard uses no ImGui windows, IDs or widgets.** It uses draw lists, two fonts and mouse IO (`ui/osk_overlay.cpp:923-994`, `:1105-1175`), so nothing collides with the menu's windows. ImGui navigation never acts for it, because keys and the pad reach ImGui only while the menu is open (`bbport_overlay.cpp:3586-3588`, `:3616-3618`).
- **Font sizes are its own.** The keyboard passes explicit pixel sizes (`DrawKey`, `ui/osk_overlay.cpp:842-853`). `ImDrawList::AddText(font, size, ...)` draws at the size it is given (`imgui_draw.cpp:1727-1752`), so LBPPC's scaled style (`ScaleAllSizes` and `FontScaleMain`, `bbport_menu_sheet.cpp:129-132`; applied in `bbport_overlay.cpp:1739-1741`) does not resize the keyboard.
- **Fonts.** The keyboard wants two `ImFont*` from its host (`ui/overlay_layers.h:22-23`). LBPPC's atlas holds embedded DejaVu Sans, the CJK merges and the menu looks' Inter and Fredoka (`bbport_overlay.cpp:3473-3498`). Adding a font is an `Init` change under `imgui_mutex`, and ImGui 1.92 rasterises on demand (comment `:3497`). Which font is a separate decision.

  The keyboard draws text at many sizes: fixed ones (34s, 25s, 26s, 32s, 30s, 19s and 16s px) and sizes shrunk to fit (`ui/osk_overlay.cpp:842-848`). Each new size bakes glyphs on the present thread the first time it is drawn. Atlas uploads already go through `Render` under `Scheduler::submit_mutex` (`bbport_overlay.cpp:3932-3936`).
- **The mouse is not fed to ImGui while the menu is closed** (`bbport_overlay.cpp:3633-3660`). The keyboard needs it while it is up. The host's two safeguards come over with it:
  - `ClearInputMouse` when the keyboard goes (`ui/overlay.cpp:118-121`). `SDL_CaptureMouse` has no meaning without the SDL backend.
  - Feeding the button release of the click that answered (`:152-155`).

  Without them ImGui keeps the left button "down". A keyboard click acts on the press (`ui/osk_overlay.cpp:1131`), so the release always comes after the keyboard has gone.
- **Clock and cursor.** `io.DeltaTime` is the last present interval (`bbport_overlay.cpp:3851`, `:3861`). The keyboard ignores it and uses its own clock. `io.MouseDrawCursor` (ImGui's own cursor) is turned on only by opening the menu (`SetOpen`, `:386`). So with the keyboard alone, the OS cursor shows, as in lbp3-recompiled (`ImGuiConfigFlags_NoMouseCursorChange`, `ui/overlay.cpp:91`).
- **Contention.** `Render` holds `imgui_mutex` while it builds the frame (`bbport_overlay.cpp:3858-3937`), and the window thread's `HandleEvent` waits on the same mutex. This is the same contention the menu has today.

  The keyboard adds file work. If `Finish` or `EndLive` runs under that lock, the learned-words write and the keyboard place write (`ui/osk_overlay.cpp:405-406`, `:331`) stall both threads. So does the first word-list read (`:203-237`). Each stall is short, but it lands on the present.

### 3. Scale: 720p to 4K, and ultrawide

- **Two scale rules.** The keyboard uses `s = min(width/1920, height/1080)` (floor 0.1) for a 793 × 528 panel (628 multiline) (`ui/osk_overlay.cpp:540-542`). LBPPC's menu uses `k = max(height/1080, 0.75)` (`bbport_menu_sheet.cpp:118-120`, applied each frame in `bbport_overlay.cpp:3863-3869`). The player cannot set a scale for the menu. The FPS counter has a scale of its own (`overlay_scale`, 50-300 %, `bbport_overlay.cpp:3180`, `:3191`).

| Window | Keyboard `s` | Panel (px) | Menu `k` |
|---|---|---|---|
| 1280 × 720 | 0.667 | 529 × 352 | 0.75 |
| 1920 × 1080 | 1.0 | 793 × 528 | 1.0 |
| 2560 × 1080 | 1.0 | 793 × 528 | 1.0 |
| 3440 × 1440 | 1.333 | 1057 × 704 | 1.333 |
| 3840 × 2160 | 2.0 | 1586 × 1056 | 2.0 |

  The rules differ only below 1080 lines (the menu's 0.75 floor) and in windows narrower than 16:9, where the keyboard follows the width.
- **Small text at 720p.** The hotkey badges' text is `max(8, 16s)` px (`ui/osk_overlay.cpp:703`): 10.7 px. The length counter is `19s` px (`:940`): 12.7 px. Legibility at 720p is a thing to look at in a prototype.
- **Coordinates.** The overlay works in swapchain pixels: `DisplaySize` (`bbport_overlay.cpp:3860`), and the mouse multiplied by the pixel density (`:3637-3638`). The keyboard's geometry is computed from the display size every frame (`ui/osk_overlay.cpp:1125`, `:1172`). Its place is kept as a fraction of the room it can move in (`:142-147`, `:545-562`). So resizes, exclusive modes and DPI changes need nothing like lbp3-recompiled's window-change `Reset` (`ui/osk_overlay.cpp:1177-1187`). LBPPC has one window for the life of the process.
- **Ultrawide.** The overlay covers the whole window, but the game picture may not:
  - The game's layout is widened for ultrawide (`probe.c`, per the comment at `vk_presenter.cpp:823-826`), so its frame normally fills the window.
  - Frames without a 3D scene (movies, loading screens) are drawn in a 16:9 area only with `LBPPC_PILLARBOX=1` (`:827-832`). The blit fits the frame into the window either way (`:1333-1339`).

  The keyboard centres in the window and can be moved anywhere in it, including over any bars.

### 4. The dimmed game behind it

- **The base is already black.** The overlay draws into the swapchain image after the presenter has cleared it to black and blitted the game frame into it, letterboxed or fitted (`vk_presenter.cpp:1325-1339`, then `:1395-1396`). A full-window black rectangle at alpha 96 (`ui/overlay_layers.h:30`) dims the game, and any bars stay black.
- **Who draws the dim.** In lbp3-recompiled the host draws it, not the keyboard (`ui/overlay.cpp:195-196`; `ui/osk_overlay.cpp:927`). LBPPC's overlay has no dim of any kind today, so whoever hosts the keyboard in `Render` draws it.
- **Captures stay clean.** The video recording, the bug report's picture and the effect capture all read the game image before the overlay is drawn:
  - recording `vk_presenter.cpp:668-684`, and `record_generated` `:786-797`;
  - bug report picture and effect capture `:1340-1362`.

  So neither the dim nor the keyboard, with its typed text, ever lands in a recording or a report picture.
- **HDR is not checked here.** The overlay's pipeline is built once for the surface format in use at `Init` (`vk_presenter.cpp:186`; `bbport_overlay.cpp:3508`, `:3533-3537`), and the swapchain can switch to an HDR format (`vk_swapchain.cpp:240`). The menu already lives with this. A translucent dim would show any mismatch more than the menu does.

### 5. Frame generation and the 60 fps extra presents

**Yes: the overlay is drawn on every presented image, generated ones included.**

- **One place presents.** `swapchain.Present` is called only from `PresentImage` (`vk_presenter.cpp:1443`; `vk_swapchain.cpp:468` is the only `presentKHR`).
- **That place draws the overlay.** `PresentImage` calls `NotePresent` and `Render` for each image (`:1364-1396`). `Present` calls `PresentImage` for each generated frame and then for the game's frame (`:1045-1053`, `:1091`). `Init` sizes the overlay's buffers for this (`num_images × (MaxGenerated + 1)`, `:184-187`).
- **Generation never sees the overlay.** Frame generation reads the game's composed frame (and the picture before the UI), before any present (`:698-755`). The overlay is drawn afterwards, into the swapchain image. So the keyboard is never interpolated and cannot ghost. Every image shows the keyboard's current state.
- **The 60 fps extra frames are ordinary guest flips.** The 60 fps code marks the flip `'E'` and calls the game's own flip (`runtime_lbp3_60fps.c:5877-5880`). Both flip entry points pick up the mark:
  - `sceVideoOutSubmitEopFlip` takes it with the discard flag and submits on the flip interrupt (`video_out.cpp:405-447`);
  - `sceVideoOutSubmitFlip` takes it for a flip without an end-of-pipe event (`:234`).

  From there the flip is presented like any other (`driver.cpp:767-768`, `:437-459`). Extra frames are left unpresented only in test modes, or at camera cuts (`runtime_lbp3_60fps.c:5867-5870`, `:11104`). Those take the discard branch (`driver.cpp:757-766`), which presents nothing, so there is nothing to draw the overlay on.
- **By default, 60 fps and frame generation run together.** Frame generation generates between the game's real and extra frames. Only `LBPPC_60FPS_WITH_FG=0` brings back the one-or-the-other rule (`bbport_settings.cpp:424-438`, `:457-460`; the gate the 60 fps code asks is `lbp3gpu_60fps_wanted`, `lbp3_api_union.cpp:153-155`). `runtime_lbp3_60fps.c:70-72` still describes the other repo's rule. So the present rate can be the game's 30, doubled by the extra frames, and multiplied again by frame generation.

The consequence is the cadence, not the picture. If the keyboard's per-frame work runs in `Render`, it runs once per present, at whatever that rate is. Generated frames are spread evenly between the game's frames (`vk_presenter.cpp:1021-1056`). The keyboard's logic is time-based (§ "What the keyboard expects"), so a varying rate is harmless.

What would hurt is no presents at all (§1 Drawing). Generated frames are dropped when the presenter falls behind (`:1030-1032`, `:1047-1048`), which only lowers the rate.

### 6. The in-game menu opening over the keyboard

Settled on the map: Insert opens the menu over the keyboard, the keyboard waits underneath unchanged, and L3+R3 belong to the keyboard. Today's code does the opposite on both counts.

- **Insert is swallowed while the text box is up.** Every key-down goes to the text branch and `continue`s (`window.cpp:641-656`) before `BbOverlay::HandleEvent`, where the menu key is checked (`bbport_overlay.cpp:3578-3585`).
- **L3+R3 still opens the menu over the text box.** Only Cross and Circle are taken by the text branch (`window.cpp:657-667`). The combo is tracked from SDL button events in `HandleEvent` (`bbport_overlay.cpp:3597-3615`). With `BB_MENU_PAD=back+start` the combo is Back+Start (`:111-119`).

  On pads without a touch surface, Back is also the touch-pad click (`runtime_pad.c:1272-1273`), which the keyboard reads as Cross (`ui/osk_overlay.cpp:483`). Under option (A) the two would overlap: Back+Start would both press a key and open the menu.
- **With the menu over today's box, the dialog still takes input.** Typing still goes to the box (`window.cpp:641-656`). Worse, a Cross pressed to use the menu also accepts the dialog: through `window.cpp:657-667`, and through `dialog_buttons` on the pad thread, which runs whenever the overlay captures input (`runtime_pad.c:1564`).

  For "waits underneath unchanged", the keyboard must take no keys, text, mouse or pad while the menu is open. The keyboard handles this as "not on top" (`ui/osk_overlay.cpp:1037-1045`). When the menu closes, it must ignore whatever is still held (`Rearm`, `:340-356`, `:1046-1049`). For example, Esc closes the menu on key-down (`bbport_overlay.cpp:3582-3583`), and its key-up then reaches the keyboard.
- **Layering.** The keyboard draws on the foreground draw list (`ui/osk_overlay.cpp:924`), which ImGui renders after every window. LBPPC's menu is ImGui windows (`bbport_overlay.cpp:2392`; `bbport_menu_sheet.cpp:247`), so drawn unchanged, the keyboard covers the menu. In lbp3-recompiled the menu is also drawn on the foreground list, after the keyboard (`ui/menu_overlay.cpp:171`, `:261`; `ui/overlay.cpp:197-213`), so the problem never came up there.

  ImGui gives two ways to put the keyboard under LBPPC's windows:
  - the background draw list, drawn before all windows;
  - a full-screen window created with `NoBringToFrontOnFocus`, which ImGui puts at the back (`imgui.cpp:6791-6792`).

  Either way, the counter, trophy and corner notices, warning banner, recording badge, invitation and save list (all windows) also draw over the keyboard wherever they overlap it.

  The counter and the trophy window take no input (`NoInputs`, `bbport_overlay.cpp:3187-3190`, `:1662-1664`). Still, a click that lands on one of them while it sits over the keyboard still reaches the keyboard, because the keyboard reads raw mouse state (`ui/osk_overlay.cpp:1131`).
- **A second dim?** lbp3-recompiled dims each layer under the top one once more (`ui/overlay.cpp:212`). LBPPC's menu dims nothing today, so whether the menu dims the keyboard is a look decision.
- **Text input for the menu.** The menu's own text fields (Ctrl+click on a slider) need SDL text input. See §8.

### 7. The Create-mode mouse, and the mouse as the touch pad

Both mice already step aside whenever `CapturesInput()` is true, so the keyboard must be part of it, as the text box is (`bbport_overlay.cpp:3743-3745`).

**Relative mode is dropped.** It has two owners, and both let go while the overlay captures input:

- the window's mouse capture (`WantsMouseCapture`, `window.cpp:742-749`, applied at the end of each `PollEvents`, `:737`, `:751-776`);
- the Create mouse (`Lbp3Mouse::Tick`, `lbp3_mouse.cpp:116-125`).

So while the keyboard is up, the pointer is an ordinary cursor, which is what the keyboard's mouse needs. The cursor hides on controller use and comes back on real mouse movement (`UpdateCursor`, `window.cpp:778-792`). That fits the keyboard's own rule that hover follows the pointer only when it moves (`ui/osk_overlay.cpp:306-308`, `:1126-1130`).

**The mouse as the touch pad** needs `mouse.captured` (`runtime_pad.c:1303`). While the keyboard is up the finger is lifted and reset (`:1369-1372`). Leaving capture drops buttons held (`window.cpp:764-772`), and pad buttons still held when the overlay lets go stay hidden until released (`runtime_pad.c:1522-1524`, `:1585-1588`).

The dialog's pad sample leaves out the captured mouse (`:1305-1307`). So under option (A) the touch-pad mouse cannot press the keyboard's keys. The mouse is only a pointer while the keyboard is up.

**The Create mouse** (`Lbp3Mouse`) reports `captured` while the overlay holds input (`lbp3_mouse.cpp:208`), and the runtime then neither steers nor presses (`active`, `runtime_lbp3_mouse.c:846`, `:864`). But its observer sees every window event before the overlay (`window.cpp:678`). It moves its pointer with every motion and click made on the keyboard (`lbp3_mouse.cpp:40-57`) and remembers a click until the next poll (`:53-56`, `:214-215`).

While the keyboard is up, each pass's poll consumes those clicks harmlessly. But the click that answers can be read by the first poll after the keyboard is gone. The pointer is then wherever the player left it on the keyboard, so in Create the Popit cursor likely heads there. The steering code was not read for this.

The Create mouse's buttons go to `runtime_mouse_pad_buttons` (`runtime_lbp3_mouse.c:862-879`). Nothing in this checkout reads that variable outside `runtime_lbp3_mouse.c`, despite its comment ("read by runtime_pad.c", `:52`). So no pad press leaks through that path today. The cursor jump is the thing to watch in a prototype.

### 8. SDL text input: `UpdateTextInput`

- **The rule is the menu's only.** `UpdateTextInput` turns SDL text input on only while the menu is open and an ImGui widget wants text (`bbport_overlay.cpp:3549-3561`). `PollEvents` skips it while the text box is active (`window.cpp:514-516`). The text box starts and stops text input itself (`:501-512`).
- **The keyboard toggles text input where LBPPC can't.** It calls `SDL_StartTextInput` and `SDL_StopTextInput` from its own thread (`ui/osk_overlay.cpp:376`, `:332`), and LBPPC must do both on the window thread (`window.cpp:501`). Both rules fold into one poll on the window thread: text input on while the keyboard is up, or while the menu is open and a widget wants text.
- **The menu over the keyboard needs no extra rule.** If text input stays on, typed characters go to the menu, because `HandleEvent` gives text to the menu while it is open (`bbport_overlay.cpp:3624-3631`).
- **Text that arrives after the layer changed.** lbp3-recompiled guards against text events that come after the layer that took the key-down has gone (`g_dialogKeys`, `ui/overlay.cpp:143-146`, `:157`). That matters to LBPPC only if a key that types also opens or closes a layer. Insert and Esc type nothing.

## Seams

| Seam | Today | What the keyboard needs there |
|---|---|---|
| `window.cpp` `PollEvents` event order (`:585-707`) | Text branch first, swallowing every key-down | Insert first, then the menu if open, else the keyboard. Invitation guarded by "keyboard up". |
| `BbOverlay::HandleEvent` (`bbport_overlay.cpp:3564-3664`) | Mouse, text and pad fed to ImGui only with the menu open. L3+R3 always toggles. | Mouse fed while the keyboard is up, plus the release after it goes. Combo held off while it is up. |
| `BbOverlay::UpdateTextInput` (`:3549-3562`), `window.cpp:514-516` | Menu only, skipped while the box is up | One rule for both, on the window thread |
| `BbOverlay::Render` (`:3850-3937`) and `Visible` (`:3674`) | Box drawn as an ImGui window | Dim and keyboard below the menu's windows. `Visible` includes the keyboard. |
| `CapturesInput` (`:3743-3745`) | Menu, box, invitation, list | Plus the keyboard, as an atomic set at `Show` |
| `bbgpu_text_input_*` C ABI (`bbgpu.cpp:443-463`) and `ime_*` (`runtime_services.c:481-514`) | Two strings in, 512-byte poll out, no close | The full request, a big enough answer, `Close` on Abort/Term |
| `dialog_buttons` / `sample_local` (`runtime_pad.c:1549-1559`, `:1608`) | Player 1's Cross and Circle | A pad snapshot for the dialog's player, if option (A) |
| `Init` fonts (`bbport_overlay.cpp:3473-3498`) | DejaVu Sans, CJK, Inter, Fredoka | The keyboard's two fonts (another decision) |

## Options for the wiring ticket

**Where the keyboard's logic runs.**

- **In `Render`, on the present thread, as in lbp3-recompiled.** Window events reach it from `HandleEvent` under `imgui_mutex`.
  - For: least change to the copied overlay code. The mouse and the drawing share one ImGui frame.
  - Against: no present means no keyboard (§1). Its SDL calls move to the window thread. Its file writes happen under `imgui_mutex`.
- **On the window thread, with `Render` only drawing a copy of its state.**
  - For: keeps working without presents.
  - Against: the mouse logic reads ImGui's per-frame state (`ui/osk_overlay.cpp:1126-1160`) and the display size, which only `Render` has. It would have to be rewritten onto SDL events. A larger departure from code the map says is copied.

The facts favour the first, with a check in the scripted test that the game keeps presenting while the dialog is up.

**Where the pad comes from.** The sources are (A), (B) and (C) in §1. (A) is the only one that keeps `input.ini`, the Players page and `BB_PAD_FILE`, and the map's scripted check needs the last of these. Its costs:

- a snapshot handed across threads without the big locks;
- a freshness rule;
- sampling the dialog's player rather than only player 1.

**How it is layered.**

- Background draw list.
- A back window.
- The foreground list, moved under the menu only while the menu is open.

The first two cost nothing but put LBPPC's corner windows over the keyboard. The third keeps lbp3-recompiled's order when the menu is closed, at the cost of two draw paths.

## Risks

- **The game stops presenting while the keyboard is up.** If its logic is in `Render`, it freezes and can't be answered (§1, §5). There is indirect evidence against this: the dialog is answered today through `dialog_buttons` on the game's pad reads (`runtime_pad.c:1544-1547`, `#19`), so the game reads the pad while the dialog is up. Presents are not proven.
- **A click that answers leaves ImGui's button down,** unless the release is fed or the mouse cleared (§2). The Create mouse may also read that click, and the pointer's place, after the keyboard is gone (§7).
- **Lock order** between `runtime_pad.c`'s `lock` and `imgui_mutex` for any pad hand-over (§1).
- **One-off hitches on the present thread:** the word list read on the first suggesting keyboard (`ui/osk_overlay.cpp:203-237`), glyph baking at new sizes (§2), and the learned-words and place writes on close (`:405-406`, `:331`).
- **A rebound F7/F8 hotkey** on a letter swallows that letter (§1).
- **Back+Start as the menu combo** overlaps the touch-pad click on pads without a touch pad (§6).
- **HDR output:** the overlay pipeline's format is fixed at `Init` (§4). Not checked.

## Could not settle by reading

- **Whether LBP3 keeps flipping, and at what rate, while the IME dialog is up.** `runtime_lbp3_60fps.c:88-89` says dialogs flip through the game's other flip callers at rate 1, which is 30 Hz while the game wants 30. The text box being drawn and answered today suggests presents continue. A run with `BB_FPS_LOG=1` (`bbport_overlay.cpp:3829-3847`) while a name field is open would settle it.
- **Whether the game reads players 2-4's pads while the dialog is up.** That decides whether option (A) can serve the dialog's `user` without another source.
- **Whether lbp3-recompiled's 1.93 WIP and LBPPC's 1.92.9b differ in anything the keyboard draws.** The functions it calls exist in 1.92.9b (see Sources). Rendering was not compared.

## Found on the way (other tickets)

- **Logs carry the typed text today.** The runtime prints it (`runtime_services.c:479`), and lbp3-recompiled's keyboard logs both its prefill and its answer (`ui/osk_overlay.cpp:377-378`, `:418-419`). The map settled that logs never record the typed text.
- **Today's typed text also goes into the window's title bar** (`window.cpp:491-494`).
- **The free camera's F8 lock** is toggled before its capture check (`lbp3_freecam.cpp:102-109`), so it works while the overlay holds input.
