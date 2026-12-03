# How LBPPC's controller input can reach the on-screen keyboard

Research for [rexyness/LBPPC#2](https://github.com/rexyness/LBPPC/issues/2), a ticket of the map
[#1](https://github.com/rexyness/LBPPC/issues/1). It records facts and trade-offs only. The decision belongs to the
ticket "How the on-screen keyboard is wired into LBPPC".

Sources, with line numbers as of:
- LBPPC `main` at `e8e231a`: paths without a prefix.
- lbp3-recompiled (`D:\Recomps\lbp3-recompiled`) at `0598ebb`: prefixed **r:**. Its keyboard was built in
  `334a044`..`156adda`.
- lbp3-pc's notes (`D:\Recomps\lbp3-pc\.scratch\lbp3-port`) at `56671e6`: prefixed **notes:**. These are someone's
  static analysis and test notes, not code.
- The game: LittleBigPlanet 3 US 1.28 (CUSA00473) eboot, disassembled from lbp3-recompiled's cached copy
  (`analysis/disasm_cache/analysis_eboot.elf.text.elf`, offsets from the module base). The copy was checked against the
  notes: `0x55918f` is `call 0xe0faf0`, the ImeDialog Init thunk named in notes: m2/ime.md:7,12. The European eboot
  (CUSA00063) was not looked at.

## Short answer

- **Path A, the runtime's pad reading,** already produces everything the keyboard needs: every button, both sticks and
  the triggers, for any one player, in the remapped PS4 layout. Today, though, only player 1 is read while a dialog is
  up, only the buttons reach the text box, and the PC keyboard's bindings are left out on purpose. It runs on the game's
  pad thread. Held-button repeat needs a per-read state plus a clock, which this path provides.
- **Path B, SDL events on the window thread,** knows which physical controller pressed (`which`). It does not know
  which player that controller belongs to, ignores `input.ini` remaps and the scripted test pad, follows at most 4
  controllers, and gives no repeat. The window keeps every controller's axes, but today neither the menu nor the text
  box uses a stick or trigger.
- **`ImeParam.user`:** the eboot reads it, for each request, from the record matching the id that request carries. It
  is not hard-wired to the initial user. Two things can only be seen in a run: whether a request made by player 2
  carries player 2's id, giving user 2, and whether player 2 can open a text field at all. LBPPC neither keeps nor logs
  the field today, so that run needs a one-line log first.

## What the keyboard reads from the controller

lbp3-recompiled's keyboard polls one `PadData` per frame on its presenter thread (r: osk_overlay.cpp:429-516, called
from r: ui/overlay.cpp:183 through r: osk_overlay.cpp:1037-1051). It uses:

| Input | Use |
|---|---|
| D-pad | Move the selection (r: osk_overlay.cpp:467-470) |
| Left stick | Moves the selection like the d-pad: the dominant axis past 64 of 128, released inside 40 (r: :71-72, :439-451) |
| Right stick | Moves the panel (r: :452-464) |
| Cross, and the touchpad click | Press the selected key (r: :482-492) |
| Circle | Cancel |
| R2 | Confirm (r: :472-481) |
| Square | Backspace |
| L1, R1 | Move the cursor (r: :493-495) |
| L2 | Shift on release; L2 + Triangle switches to symbols (r: :496-511) |
| Triangle | Space (r: :507) |
| L3 | Specials (r: :512) |
| R3 | The first suggestion (r: :513) |

Repeat comes from `Repeater` (400 ms delay, then every 70 ms; r: osk_model.h:160-174). `Update(down, nowMs)` is fed the
held state every frame, so the keyboard needs a held state it can sample, not only press events. Typing on the PC
keyboard and the mouse come separately, as SDL events (r: osk_overlay.cpp:1053-1100; r: ui/overlay.cpp:160).

The pad read leaves out the PC keyboard's controller actions: `input::Read(0, pad, false)` (r: osk_overlay.cpp:321-327).
The comment at r: input/gamepad.h:35-40 says why: Space would also be Cross, the arrows the d-pad, and so on, while the
keyboard takes typed keys as key events.

## The threads involved

- **The game's pad thread.** It calls `scePadReadState` (`pad_read_state`, src/runtime_pad.c:1753-1781) under
  `runtime_pad.c`'s `lock` (:1757, :1766), about 83 reads a second (docs/support/BUGS.md:159). notes: coop/re.md:13-16
  describe this thread as a 12 ms kernel timer that polls every opened pad.
- **The game's main thread.** It opens the dialog (`ime_init`, src/runtime_services.c:481-498) and polls it once a
  frame (`ime_status`, :501-508; notes: m2/ime.md:12-13).
- **The window thread, `bb:window`.** It runs `PollEvents` in a loop with `SDL_Delay(1)` (gpu/shim/bbgpu.cpp:314-328)
  and handles every SDL event (gpu/shim/window.cpp:498-740).
- **The present thread.** It draws the overlay: `BbOverlay::Render` (gpu/shim/bbport_overlay.cpp:3850, called from
  gpu/shadps4/video_core/renderer_vulkan/vk_presenter.cpp:1396) runs under `imgui_mutex`
  (bbport_overlay.cpp:94, :3858). The window thread takes the same mutex in `HandleEvent` (:3564-3565).

How today's text box is wired:
1. `ime_init` calls `bbgpu_text_input_begin` (runtime_services.c:495; bbgpu.cpp:443-447), which reaches
   `WindowSDL::BeginTextInput` (window.cpp:469-475, under `text_mutex`, gpu/shim/sdl_window.h:84-87).
2. On the window thread, `PollEvents` starts SDL text input and calls `BbOverlay::SetTextEntry`
   (window.cpp:499-506, :491-496; bbport_overlay.cpp:3763-3768).
3. `text_entry_active` then makes `CapturesInput()` true (bbport_overlay.cpp:3743-3745), and `Render` draws
   `TextEntryBox` (:3906-3907).
4. Either path ends it: the pad thread through `bbgpu_text_input_finish` (bbgpu.cpp:449-451; window.cpp:477-483), or
   the window thread directly (window.cpp:641-667).
5. The game's `ime_status` picks the result up with `bbgpu_text_input_poll` (runtime_services.c:504-505).

## Path A: the runtime's pad reading

### What it delivers

- **Every button.**
  - `map_controls` sets every PS4 button bit from `input.ini` bindings (runtime_pad.c:1199-1219).
  - L2 and R2 count as buttons past 30 of 255 (:1218-1219; src/runtime_input_config.h:62), the same threshold as
    lbp3-recompiled (r: input/gamepad_sdl.cpp:78, :630-631).
  - The touchpad click and touches come from `finish_controls` (:1256-1279).
- **Both sticks.** They are 0..255, after `input.ini`'s deadzones and halfmode (:1226-1254).
- **Held state at every read.** It is a full `PadData` each time, so held-button repeat can be computed from it with a
  clock.
- **Today, only the buttons of player 1 reach the dialog.**
  - `sample` calls `dialog_buttons` while the overlay captures input, then returns (:1564).
  - `dialog_buttons` samples player 1 (`sample_host`, which reads `current_gamepad()`; :1290) and uses only
    `raw.buttons`, for Cross and Circle (:1549-1559). Sticks and triggers are thrown away.
- **Players 2-4 have no dialog path.** `sample_local` returns neutral as soon as the overlay captures input (:1608). A
  dialog variant would reuse the per-player pieces that already exist: `map_controls` and `finish_controls` take any
  player's host state and stick state (:1201, :1249), and each `LocalPlayer` has its own `pad` and `sticks`
  (:610-620).
- **Mapping the dialog's user to a controller is direct.** Pad handles are user ids: `pad_open` returns `user`
  (:1695), and `pad_read_state` reads `local[handle-1]` for 2..4 (:1756-1758). So user 1 is `gamepad`, the controller
  player 1 last used (:98-131, :301-326), and user N is `local[N-1].pad`.
  - A player can be logged in with no controller: the Players page's keyboard player (:992, :1020, :1603-1606). That
    case needs the fallback the map already settled (player 1).

### Remapped players, keyboard players, scripted tests

- **Remapped controllers get their remap.** The controller bindings in `input.ini` apply as in play (:1210-1213).
  - A player who swapped Cross and Circle gets the swap in the keyboard too.
  - Default side effect on pads without a touch surface (Xbox and other XInput pads): `touchpad_left = back`
    (src/runtime_input_config.c:623) and the Back combo (runtime_pad.c:373-402) turn Back into a touchpad click.
    The click lands 150 ms after release, or comes with d-pad left/right, and d-pad left/right read as released while
    Back is held (:364-371). lbp3-recompiled's keyboard treats a touchpad click as Cross (r: osk_overlay.cpp:483), so
    Back would press the selected key.
- **Keyboard bindings are left out of the dialog, on purpose.**
  - `sample_host` passes no keyboard state and no mouse buttons or wheel while `sampling_for_dialog` is set
    (:1304-1307), "the keyboard is typing (Space is often Cross)".
  - The comment above `dialog_buttons` (:1544-1547) and this ticket's body both say the keyboard bindings count. For
    the dialog they do not.
  - This matches lbp3-recompiled's `keyboard = false`. Default keyboard bindings that would collide with typing:
    Space = Cross, LShift = Circle, Enter = Options, Backspace = touchpad_right, WASD = left stick, arrows = right
    stick, IJKL = d-pad (runtime_input_config.c:555-578).
  - The mouse is not captured while the overlay captures input (window.cpp:742-749), so its bindings
    (runtime_input_config.c:604-605) are off too.
- **Scripted tests get part of `BB_PAD_FILE`.**
  - `dialog_buttons` adds `injected.buttons` (runtime_pad.c:1554-1555). The pad file's sticks, finger and tilt, and
    `BB_PAD_REPLAY`, are applied only after `sample`'s early return (:1570-1583), so they never reach the dialog.
  - The pad file is re-read at most every 20 ms (:1408). On Windows a change is seen by whole-second mtime plus file
    size (:1412-1415), so two edits of the same length within one second are missed ("left" then "down"). A typing
    script has to vary the length or wait.
  - `LBPPC_TEST_VPADS` virtual controllers (:206-264) are SDL virtual gamepads. Path A reads them like any controller,
    and path B should get their events too, though that was not checked. They have only Start, Guide, Cross, Circle,
    Square and Triangle (:223-226): no d-pad, sticks or shoulders.
  - `BB_IME_TEXT` answers the dialog at once with preset text, and nothing is shown (runtime_services.c:490-491).
  - No test covers `dialog_buttons`: tests/test_pad.c includes runtime_pad.c and stubs `runtime_ime_running` to 0
    (tests/test_pad.c:30-32).

### Thread, and how it would reach the keyboard

It runs on the game's pad thread, under `lock`, at the game's read rate. There are two ways to the keyboard's state,
which the present thread draws.

- **Push.** The pad thread hands the chosen player's `PadData` to the keyboard at each read, as `dialog_buttons` hands
  Cross and Circle to `bbgpu_text_input_finish` today.
  - Edges are judged at the pad thread's rate (about 12 ms).
  - Lock order: the present thread already takes `imgui_mutex` and then `lock`. The menu's Players page calls
    `Lbp3Runtime::PadPlayer` (bbport_overlay.cpp:1345, :1361; gpu/shim/lbp3_runtime.h:21-24), which takes `lock` in
    `runtime_pad_player` (runtime_pad.c:1844).
  - So a push made while holding `lock` must not take `imgui_mutex`. It needs its own small handoff (a mutex or an
    atomic snapshot). Today the pad thread takes no overlay mutex under `lock`: `lbp3gpu_*` reads settings
    (gpu/shim/lbp3_api_union.cpp:67-126), and `bbgpu_text_input_finish` takes `text_mutex`.
- **Pull.** The keyboard calls a new runtime function from the present thread once a frame. That is lbp3-recompiled's
  shape: `input::Read` "may read the real pad ... from any thread" (r: input/gamepad.h:35-36).
  - LBPPC has the channel already: `Lbp3RuntimeServices` (gpu/lbp3gpu.h:129-134), filled by src/probe.c:3495-3497.
    Its `pad_player` is called this way, from the present thread (above).
  - Edges are judged at the present rate. `PresentImage` draws the overlay on generated frames as well as real ones
    (gpu/shadps4/video_core/renderer_vulkan/vk_presenter.cpp:1052, :1091, :1366, :1395-1396). The rate therefore
    rises with frame generation, but `Repeater` uses a millisecond clock.
  - Sampling has side effects that would now come from a second thread, though still under `lock`:
    - `current_gamepad()` runs player 1's controller following and joining (:266-330).
    - Stick state moves on (`StickState`, :584-592).
    - The motion clock moves on (:1377-1391).
  - Today the pad thread already samples twice per read while a dialog runs: `sample_host` at :1563 returns early at
    :1294, then `dialog_buttons` samples in full (:1553). With only the menu up, `dialog_buttons` returns at :1551
    first.

### Presses held when it opens, and after it closes

- **At open.** `dialog_buttons` ignores the first read after it starts (`fresh`). It then counts only presses that
  were not held at the previous read: `pressed = buttons & ~held` (:1550-1556).
- **Reading the code, `fresh` may not be re-armed between two dialogs.**
  - It is set back to 1 only inside `dialog_buttons`, and only while no dialog is running (:1551).
  - `dialog_buttons` is reached only while the overlay captures input (:1564).
  - When a dialog ends, the window thread drops `text_entry_active` within about a millisecond (window.cpp:507-512,
    :649-654, :662-665). The game's main thread sets `ime.running = 0` only at its next `ime_status` poll
    (runtime_services.c:501-506, :478).
  - So capture usually ends before the dialog stops running, and no read sees capture still on with no dialog running.
    The reset is never reached.
  - Unless the menu, an invitation or the save list is up between dialogs, the next dialog would then start with
    `fresh = 0` and the previous dialog's `held`.
  - Example: a dialog cancelled with Circle leaves `held = Circle`. If Cross is still held when the next dialog's first
    read comes, about 3 frames after the press that opened it (notes: m2/ime.md:12), that read would see a new Cross
    and accept the prefilled text.
  - Not observed in a run, and no test covers it.
- **After close.** `hold_after_capture` hides every button from the game until all are released (:1522-1524,
  :1564, :1585-1588), and the same holds per local player (:1608, :1633-1636). The sticks are not hidden.

## Path B: SDL gamepad events on the window thread

### What it delivers

- **Events with the controller's id.** `SDL_EVENT_GAMEPAD_BUTTON_DOWN` / `UP` and `AXIS_MOTION` arrive with
  `which`, the SDL joystick id (window.cpp:559-581).
- **Held state for 4 controllers.** The window keeps each controller's held buttons and six axes in `BbPadUse::Pads`
  (sdl_window.h:124-128; gpu/shim/bbport_pad_use.h:20-38). Only 4 controllers are followed (bbport_pad_use.h:26),
  where `runtime_pad.c` opens up to 8 (runtime_pad.c:102).
- **No repeat.** SDL sends a gamepad button down once per press. The in-game menu gets its repeat from ImGui's own key
  repeat on the keys `HandleEvent` feeds it.
- **What the menu reads today.** `KeyFromGamepad` maps the face buttons, d-pad, L1, R1, Start and Back
  (bbport_overlay.cpp:426-442). L2 and R2 are axes in SDL and are not mapped. L3 and R3 only drive the menu combo
  (:3601-3615). The touchpad click is not mapped. Axis events are not handled at all (:3577-3663), so no stick reaches
  the menu.
- **No player.** Which controller belongs to which player is decided in `runtime_pad.c` and kept there, static, under
  `lock`: `gamepad` for player 1 (:74, :301-326), `local[p].pad` for 2-4 (:623). The only export,
  `Lbp3PadPlayer`, carries the controller's name, not its id (gpu/lbp3gpu.h:122-128). Filtering by player needs a new
  export, read again each frame, because player 1's controller can change while the dialog is up (:301-326).
- **Every controller counts today.**
  - The text box takes South or East from any controller (window.cpp:657-667). The menu combo and the menu's keys
    take any controller too (bbport_overlay.cpp:3597-3623).
  - Players can have a controller mirrored onto a virtual one (DS4Windows, Steam Input), which presses both at once.
    `runtime_pad.c` learns such mirrors and keeps them from counting twice (:98-100, :703-712, :826-841). Unfiltered
    events would type each key twice.

### Remapped players, keyboard players, scripted tests

- **Remaps are ignored.** Events carry SDL's positional buttons, not the `input.ini` result. The free camera does the
  same on purpose: "input.ini remaps the game's input, not the camera's" (runtime_pad.c:1638-1641).
  - Today the two paths can answer the same press differently. For a player who swapped Cross and Circle, physical
    South accepts through the window thread (window.cpp:657-667) and cancels through `dialog_buttons`. Which one wins
    depends on timing.
  - The event names would have to be mapped through `input.ini` by hand to follow a remap. The menu's Button mapping
    page has the name tables for that (gpu/shim/bbport_input_map.cpp:41-59).
- **Keyboard players:** nothing from this path. Their typing is a separate stream of key and text events on the same
  thread (window.cpp:641-656).
- **Scripted tests:**
  - `BB_PAD_FILE` and `BB_PAD_REPLAY` are invisible: only `runtime_pad.c` reads them.
  - `LBPPC_TEST_VPADS` controllers should be visible, with their six buttons (not checked).
  - `LBPPC_MENU_FILE`'s `key_press=` pushes keyboard events only (window.cpp:105-120).

### Thread, and how it would reach the keyboard

It runs on the window thread. The in-game menu shows the way: `HandleEvent` runs under `imgui_mutex`
(bbport_overlay.cpp:3564-3565), which `Render` also holds (:3858). The keyboard's state could live under that mutex, or
the keyboard could copy `BbPadUse::Pads` across, which is window-thread only today (sdl_window.h:124-128). The events
arrive at most about a millisecond after the press (bbgpu.cpp:324-328).

### Presses held when it opens

- **Buttons.** A down event comes only with a new press, so a button held from before the dialog makes no down event
  while it is up. That is why the text box's South/East check needs no guard (window.cpp:657-667).
- **Sticks.** A stick held at open keeps sending motion events as it moves. It needs a rest-first rule like
  lbp3-recompiled's: buttons held at open are ignored until released, and sticks until back inside the centre
  (r: osk_overlay.cpp:340-356, :441-451). lbp3-recompiled also re-arms when a dialog over the keyboard closes
  (r: :1046-1049).
- **Held-state snapshot.** If the keyboard reads `BbPadUse::Pads` instead of events, it needs the same rest-first rule
  for buttons too.

## Side by side

| | Path A: runtime pad reading | Path B: SDL events on the window thread |
|---|---|---|
| Buttons | All, as PS4 bits, triggers as buttons past 30/255 | All as SDL buttons; triggers are axes needing a threshold; the menu maps a subset |
| Sticks | Both, 0..255, `input.ini` deadzones | Raw axes in events and `BbPadUse::Pads`; the menu reads none |
| Repeat | Held state every read, so a clock gives repeat | No repeat; held state in `BbPadUse::Pads`, window thread only |
| One player's controller | Yes: player 1 now, players 2-4 with a dialog variant of `sample_local` | Only with a new export of each player's controller id; up to 4 controllers |
| Remapped players | Get their remap | Get the physical layout |
| Keyboard-binding players | Nothing, on purpose (they type) | Nothing |
| Mirrored controllers | Handled by `runtime_pad.c` | Double presses unless filtered by player |
| `BB_PAD_FILE` | Buttons only today; sticks after a change | Not seen |
| Thread | Game's pad thread under `lock`, or the present thread pulling under `lock` | Window thread; `imgui_mutex` to reach the overlay |
| Held at open | `fresh` and `held` (see the re-arm question) | Natural for button events; sticks need a rest rule |

## Facts that hold whichever path is used

- **L3 + R3 opens the menu over today's text box.**
  - While the text box is up, the window thread takes all key presses and text (window.cpp:641-656), plus South and
    East from controllers (:657-667).
  - Every other controller event still reaches `BbOverlay::HandleEvent` (:679), whose combo check opens the menu
    (bbport_overlay.cpp:3601-3615).
  - The map gives L3 and R3 to the keyboard, so that combo needs a gate on whatever the keyboard's "up" state becomes.
    lbp3-recompiled passes whether another layer is up when it looks for the menu hotkey (r: ui/overlay.cpp:168-174).
- **Insert does not open the menu over today's text box,** because the text box takes every key press first
  (window.cpp:641-656). The map wants Insert to open the menu over the keyboard.
- **With the menu over the text box,** Cross still answers the text box on both paths:
  - Path A: `CapturesInput()` is one OR of the menu, the text box, an invitation and the save list
    (bbport_overlay.cpp:3743-3745), so `dialog_buttons` keeps running.
  - Path B: the South/East check comes before `HandleEvent` (window.cpp:657-667, :679).

  "The keyboard waits underneath unchanged" needs a separate "the keyboard is on top" signal on either path, as
  lbp3-recompiled's `Poll(top)` has (r: osk_overlay.cpp:1037-1051).
- **The PC keyboard and the mouse** reach the keyboard only as window-thread events, whatever path the controller takes.
- **Every player's game input is neutral while the overlay captures input:** player 1's (runtime_pad.c:1294) and
  players 2-4's (:1608). Today, while one player types, the others stand still in the game.
- **Joining keeps working while a dialog is up.** `current_gamepad()` runs the join logic at every sample
  (runtime_pad.c:327-328, :861-913). The keyboard does not use Options, so a player can still join while it is up.
- **Background input.** While the overlay captures input, the dialog sample skips the "Controllers in the background"
  check (:1295). A controller can answer the text box while the game window is not focused, even with that switch off.

## Does LBP3 pass the real player in `ImeParam.user`?

**LBPPC.** `ImeParam.user` is the first field (runtime_services.c:445-449). `ime_init` never reads it, the `ime`
state does not keep it (:450), and the open log line does not print it (:496). lbp3-recompiled does not log it either
(r: hle/ime_dialog.cpp:573-575). No log in either repo can show its value.

**The eboot (US 1.28), disassembled for this ticket:**
- **`0x559710` adds a text request.** It takes an id in `edi` and refuses a second request for an id that already has
  one (`0x559740`-`0x55974c`). It stores the id at entry+4 (`0x55977a`). At entry+3 it stores the result of
  `0x3512c0(<[0x130d5b8+0x10]>, id)` (`0x55977d`-`0x55978f`). This function marks the entry pending and counts it
  only when entry+3 is non-zero (`0x5597d8`-`0x5597eb`). The notes call entry+3 "local user" (notes: m2/ime.md:11).
- **`0x559060` opens a pending entry.**
  - With entry+3 set, it looks the id up with `0x248080` (`0x559094`-`0x5590ac`). That function scans an array of
    `0x13f0`-byte records for the one whose +0x108 equals the id (`0x248080`-`0x2480c1`).
  - It then writes that record's +0xe8 to `param.userId` (`0x559120`-`0x559127`).
  - This is the "[player + 0xe8]" of notes: m2/ime.md:23. The request table's fields are in notes: m2/ime.md:11.

**What this settles.**
- The dialog's user is read for each request, from the record matching the id that request carries. It is not
  hard-wired to the initial user. That ids are kept one request per id, in a table of 4 entries (notes:
  m2/ime.md:11), fits a per-player id, but does not prove one.
- One caller looked at, the Popit request (`0x70bc40`), passes a field (+0x10) of an object it keeps on the stack
  (`0x70bbf6`-`0x70bbfd`, `0x70bc3d`). Which object that is was not traced.
- notes: coop/re.md:24 and :41 ("the keyboard belongs to the initial user") are about `sceImeKeyboardOpen`, the
  hardware keyboard, not this dialog. The same list was already wrong about saves (notes: coop/re.md:49-51).

**What it does not settle.**
- Whether record+0xe8 holds the user id LBPPC gave that player: 1 for player 1, 2..4 for players 2-4, as
  `runtime_user_login` hands them out (runtime_services.c:58-66).
- Which id each caller passes. For example, whether a Pod menu text field opened from player 2's controller is asked
  for by player 2's record or by player 1's.
- Whether players 2-4 can open a text field at all.

**The run that would settle it.**
1. A build that logs `param->user` in `ime_init`: one `printf`, not made here.
2. Two real controllers. The `LBPPC_TEST_VPADS` virtual controllers (runtime_pad.c:206-209) have only six buttons, so
   they cannot drive the Popit.
3. Player 1 renames a level from the Pod (notes: m2/ime.md:182-193, route A). Expect `user 1`.
4. Player 2, in Create, opens their own Popit, places a sticky note or speech bubble and edits its text (notes:
   m2/ime.md:38-48, :195, route B). Expect `user 2`.
5. If player 2 can drive a Pod menu, repeat step 3 from player 2's controller (search or level name).

Until then, the map's rule covers it: type with the controller of `ImeParam.user` when it names a logged-in player with
a controller, else player 1's.

## Options for the wiring ticket, with their costs

These are laid out without a pick.

1. **Push from the pad thread (path A).**
   - What it is: extend `dialog_buttons` into a "dialog sample" for the dialog's player, with a `sample_local` variant
     for 2-4, and hand the whole `PadData` to the keyboard at each read.
   - Gains: `input.ini` remaps, mirror handling, player assignment, `BB_PAD_FILE` buttons (sticks too if the inject
     merge moves up), and edges at the pad thread's 12 ms.
   - Costs:
     - a handoff that does not take `imgui_mutex` under `lock`;
     - input arrives only while the game reads the pad (it does today, since the text box depends on it);
     - the `fresh` re-arm question above has to be fixed or designed around.
2. **Pull from the present thread (path A's data, lbp3-recompiled's shape).**
   - What it is: a new `Lbp3RuntimeServices` entry, next to `pad_player`, that samples player N with the keyboard and
     mouse off under `lock`. The keyboard calls it once a frame from `Render`.
   - Gains: lbp3-recompiled's `ReadPad`, `Rearm` and `PollPad` (r: osk_overlay.cpp:321-356, :429-516) carry over
     nearly as they are, `Repeater` included. The lock order matches the Players page.
   - Costs:
     - sampling side effects (player 1 following, joining, stick and motion state) from a second thread;
     - edges at the present rate, which varies with frame generation;
     - the same `sample_local` variant for players 2-4.
3. **Window-thread SDL state (path B).**
   - What it is: the keyboard reads events or `BbPadUse::Pads` under `imgui_mutex`, as the menu does.
   - Gains: no new crossing into `runtime_pad.c` for input, and about 1 ms latency.
   - Costs:
     - a new export of each player's controller id, re-read each frame;
     - remaps lost (or re-implemented from `input.ini`);
     - no `BB_PAD_FILE`;
     - 4 controllers at most;
     - mirrors would double;
     - its own repeat and rest rules;
     - triggers as axes.

**Whichever option is taken:** the PC keyboard and mouse come through the window thread. L3 + R3 and Insert need the
gates described above, and something must tell the keyboard when the menu is on top of it.

**What the facts favour:** a path-A source (option 1 or 2). It already produces the full PS4 `PadData` per player, in
the player's own layout, with mirrors and player assignment handled. Path B would have to rebuild all of that. Between
1 and 2, option 2 keeps lbp3-recompiled's keyboard code closest to how it is. Option 1 keeps every SDL controller read
on the thread that does them now.

## Not settled here

- **`ImeParam.user` at run time** for players 2-4: the run above.
- **Whether `fresh` really stays stale between dialogs:** a reading of the code. A test that drives `dialog_buttons`
  across two dialogs would show it; tests/test_pad.c stubs the dialog out today.
- **Which object the Popit's request id (+0x10) comes from,** and the ids the other callers pass (notes:
  m2/ime.md:37-61). The run above answers the same question more directly.
