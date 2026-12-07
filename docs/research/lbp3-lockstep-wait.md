# What LBP3 waits for before its world steps in online co-op

Research for the ticket of the same name (map: "Online co-op that holds together in LBPPC"). The source is the v1.28
eboot, read statically with the Ghidra kit in `D:\RE\lbp3` (Ghidra 12.2 headless, project `ghidra/eboot`). Nothing was
run live.

Offsets are eboot offsets, the same as `GADDR(off)` in LBPPC. This file holds prose and offsets only. Decompiled
excerpts stay in the kit's notes (`D:\RE\lbp3\notes\coop_lockstep.md`), which are not part of this repository.

Confidence:
- **high**: read directly in the code, with the whole call chain checked.
- **medium**: read in the code, but it rests on a table or naming, or one link of the chain was not checked.
- **low**: an inference.

## The answer in short

1. **A held game is not waiting for data. Its world keeps stepping and its players do not move.** (high)
   - The held game's `Sync: frame N` lines keep coming with growing N. The sync record is made only in `0x256cc0`.
   - `0x256cc0` is called only from the confirmed world step `0x254450`. That step is called only from the main loop
     (`0xb2aa`), and only after `0x3ae640` has handed over a frame of combined inputs from the game host.
   - The world hash (`0x1acaa0`) covers only the players' matrices: up to 4 players, 0x100 bytes. So a hash that stays
     the same while the frame number grows means the game consumed frames and its players did not move.
   - This corrects the reading in `docs/support/BUGS.md` ("Co-op divergence"), which says LBP3 is not stepping its
     world and waits for the other player's data.
   - The hook at `0x256d9a` has been in `src/probe.c` since 672de31 (2026-11-04), before the 0.1.2 logs.
2. **Per frame, each game sends its new inputs to the game host.** (high)
   - The message is `INPUTS` (type 14), sent from `0x358180` once per rendered frame.
   - The game host answers with `COMBINED_INPUTS` (type 15) for each frame. Every game steps one frame per
     `COMBINED_INPUTS` it consumes, the host included.
   - Both messages travel in LBP3's own reliable, in-order message layer on one P2P datagram socket (type 6, port and
     vport 3658), through `sendto` and `recvfrom`. The game uses no sceNetP2P or RUDP library.
3. **The two likeliest causes of the hold**, both local to the held game:
   - Its world is paused: the flag at world`+0xac8` freezes every object while frames and sync checks go on.
   - Its controller records don't match the player ids in the frames, so `0x248a60` skips every input.
   - Which of the two it is can be told apart by one value: the simulation frame counter against the game frame counter.
   - See "Ranked causes" below.

## 1. Transport

- **The socket is created in `0x35ef30`.** (high)
  - It is a POSIX `socket(AF_INET, 6, 0)`. Type 6 is SCE_NET_SOCK_DGRAM_P2P.
  - It is bound to port 3658 and vport 3658, and set non-blocking.
  - The MTU comes from `sceNetCtlGetInfo(3)`, clamped to 1450 or less.
  - The same function creates the NP signaling context (callback `0x3778d0`).
  - `sceNetSend`, `sceNetRecv` and `sceNetConnect` are only FMOD's network sockets (`0xa56e30`, `0xa56f80`). `socket(2,3,1)` in `0x35f190` is the ICMP ping.
- **Peer addresses come from signaling.** (high)
  - `0x377b20` polls each signaling connection. At state 0 it calls `sceNpSignalingActivateConnection`.
  - Once the callback reports the connection established, it reads the peer's address and port with
    `sceNpSignalingGetConnectionStatus`. It registers them with the message manager (`0x3668f0`) and the lockstep
    layer (`0x3af7b0`).
  - At state 5 (the connection is dead) it drops the player (`0x34e9f0`).
- **Receiving: `0x378b60` drains `recvfrom` into a 1600-byte buffer (0x640) without blocking.** (high)
  - A datagram longer than 1600 bytes, or an error, ends the drain until the next call.
  - Each datagram goes to the peer whose registered IP and port equal the sender's address.
  - A datagram from any other address is dropped without a log.
- **Sending: `0x37de30` packs queued messages into packets of at most max(300, MTU − 41) bytes.** (high for the
  packing, medium for the size limit)
  - The destination is the peer's registered address, with vport 3658.
  - `0x37e610` adds a 5-byte trailer (a time stamp in 6 ms units, a packet number and a loss byte), then calls `sendto`.
  - `0x37de30` records a message's first and latest send times. Flagged messages also count down a try budget.
  - The resend interval and the rule for giving up were not read (open).
- **Reliability: messages are reliable and in order within each "class".** (high)
  - Each message carries a 16-bit id, and acks ride inside messages (`0x37f040`).
  - `0x37ede0` drops duplicates (a list of up to 1000 recent ids per peer).
  - `0x37f270` delivers a class strictly in id order. A missing id holds back every later message of that class
    until it arrives (head-of-line blocking).
  - There are three classes per peer:
    - class 0: in-order stream at peer`+0x40`, next id at `+0x50`;
    - class 1: in-order stream at peer`+0x58`, next id at `+0x68`;
    - class 2: a raw byte stream at `+0x70`, with no ids.
  - Messages still waiting for an earlier id sit at peer`+0x268`, with the count at `+0x270`.
- **Channels and classes: the message manager (`DAT_0130d638`) works in channels 0-8.** (high)
  - Begin a message: `0x37a710`. Commit: `0x37a8a0`. Peek: `0x379ab0`. Consume: `0x379ff0`. Put back: `0x37a230`.
  - A table at `0xe1d340` maps each channel to a class:
    - channels 3, 5 and 7: class 0;
    - channels 4, 6 and 8: class 1;
    - channel 2: class 2;
    - channels 0 and 1: chosen per connection by `0x3672a0`.
- **The lockstep layer (`DAT_0130d5c0`) chooses the channel from the message type in `0x3adbf0`.** (high)
  - Channel 7: `LOADED_LEVEL` and `UNBLOCK_LOADING`.
  - Channel 5: the level-switch messages (`REQUEST_PRELOAD` .. `COMMIT_LEVEL_SWITCH`) and `UPDATE_DATA_LABELS`.
  - Channel 3: everything else.
  - A message over 1 MiB drops the peer.
  - Handlers are registered per type by `0x3adb00`, from 108 call sites. They are dispatched by `0x3add00`.
- **The message type names are an enum in the string table at `0xe7a534`.** (high)
  - Its order is confirmed twice: type 61 (`DIVERGENCE_DATA`) is registered to the sync receiver, and the frame reader
    checks for type 15 (`COMBINED_INPUTS`).
- **Not the co-op path.** (high)
  - The code at `0x42000`-`0x47000` is the PS3 cross-play link: it registers `CROSSPLAY_ACTIVATE`.
  - It holds the strings "NetReliableOutManager" and "NetUnreliableOutManager" (`0x3c0e80`, `0x3c22f0`) and a
    10-second "UpdateConnectionRunning error timed out" (`0x45230`).

## 2. What each player sends per world frame

- **`INPUTS` (type 14), from `0x358180`**, called once per rendered frame at the end of the main loop. (high)
  - It sends only while the local user is in the lockstep player table.
  - It builds the new input entries (`0x358480`, 0x2d0 bytes each) and keeps them in a pending queue.
  - It sends them to the peer chosen at lockstep`+0x191c` (normally the game host) on channel 3, which is class 0
    (reliable, in order).
- **An input entry** starts with a player id (+0), a slot, a frame number and an input sequence number, then the pad
  and poppet state. (medium for the field meanings)
- **`COMBINED_INPUTS` (type 15), from the game host, read on channel 4 (class 1).** (high for the reading side)
  - `0x3ae640` asks `0x3ae1d0` for one frame from the game-host peer (lockstep`+0x1808`).
  - If the message at the head of channel 4 is not type 15, it is put back and no frame is returned.
  - After each step, `0x359a50` drops local pending inputs that the frame confirms.
- **The host side is a separate thread, the "game host thread" (`0x39c290`).** (medium; the send of type 15 itself was not traced)
  - It waits in `select` for up to 33.3 ms, then builds frames from the queued inputs (`0x3a0900` → `0x39ee60` → `0x35c2a0`).
  - It broadcasts through `0x3a24c0` → `0x3a23e0`. Each kind of broadcast goes only to connections whose phase
    (connection`+0x130`) has reached 1, 2, 6, 8 or 9.
- **The sync check is `DIVERGENCE_DATA` (type 61) on channel 3, every 60 game frames.** (high)
  - It is sent from `0x256cc0`. A skip counter at game`+0x560` can delay it.
  - The record holds the sender's id, the level ("where", game`+0x2f8`), the frame, the hash and the session
    (game`+0x564`). Records are kept at game`+0x550`.
  - The receiver is `0x269eb0`, through handler `0xb82270`. On the same frame, id and level with a different hash
    (and flag game`+0x5e8` clear, 2 or more players), it shows the "diverged" message (`0x34efa0`) and clears the
    records.
  - It skips the comparison while world`+0x9c0` is set.
  - LBPPC's anchors are `SYNC_SEND_SITE 0x256d9a` and `SYNC_RECEIVE_SITE 0x269ed6` in `src/probe.c`.

## 3. Where a world waits, and for how long

- **The step loop in the main loop (`0x9d70`, ~`0xaf00`-`0xb2aa`) runs up to MaxCatchupFrames steps per rendered
  frame** (settings`+0x144`, default 3). (high) It stops when any of these holds:
  - no frame from `0x3ae640`;
  - the stage gate `0x371cd0` says no (it is checked inside `0x3ae640`);
  - the flag at world`+0x58`→`+0x200` is set;
  - `0x878cd0` together with `0x25a340(world)`;
  - the player-count checks.
- **No step for more than 3.0 s** shows a notice (text id `0x88440cf0`). It does not drop anyone. (high)
- **There is no in-game timeout on missing frames: a starved world just waits.** (high for the code read, medium that nothing else watches it) What does end the session or drop the partner:
  - Signaling reports the connection dead: `0x377b20`, state 5, then `0x34e9f0`. (high)
  - A sync difference: `0x269eb0`. LBPPC's probe tolerates 3 in a row. (high)
  - A message over 1 MiB. (high)
  - The host thread's per-phase connection timeouts in `0x3abee0`. (medium on the defaults)
    - The limit is a setting × 4 s: 120, 50, 30 or 90 by phase, so minutes with the eboot's own defaults.
    - After 5 expiries in a row, `0x3a1d00` queues a disconnect.
    - Phases 3 and 9 have no timeout. Phase 9 is the highest phase a broadcast requires, which reads as "in a game".

## 4. What gates the first steps after a load into the Pod

- **The party stage gate `0x371cd0`.** (high for the mechanism, medium for the names)
  - It reads the current party operation and step (`DAT_0130d5e0` `+0x24c`, `+0x250`), maps them through the table at
    `0xe1c990` to a stage, and blocks frames in these stages:
    - connecting to the host or to the rebroadcaster (stages 4-7);
    - choosing a prospective party or game host (stages 43-44);
    - waiting for the party leader to finish joining, for party data, or for host migration to finish, each while a
      flag or check holds.
  - The stage names come from the `E_PARTY_STAGE_*` string order only.
- **The level switch messages and their handlers.** (high for the handlers; who waits for `LOADED_LEVEL` is open)
  - `REQUEST_PRELOAD`, `CANCEL_PRELOAD`, `PRELOAD_RESULT` and `COMMIT_LEVEL_SWITCH` (types 18-21): handlers
    `0xba9a40`, `0xba9950`, `0xba9860` and `0xba93b0`.
  - `CHANGE_LEVEL` (16): `0xba94e0`.
  - `LOADED_LEVEL` (102): its handler `0xba8dd0` only consumes the message. The code that really waits for it must read
    channel 7 directly. Candidates are the other readers of `0x379ab0`: `0x37d0e0`, `0x399970`, `0x3f9510` and `0x39f0e0`.
  - `UNBLOCK_LOADING` (103): `0xba8ce0` → `0xba81f0`, on `DAT_0130d5e8+0x320`.
- **The player list.** (high for the handlers; their timing against frames is open)
  - `REQUEST_CHANGE_PLAYERS` (12, handler `0xba9750`), `SET_NUM_PLAYERS` (13, `0xba95f0`) and `PLAYER_SPAWN`
    (56, `0xb22eb0`) are class 0 messages.
  - Frames are class 1, and the two classes are ordered independently.
- **The world pause flag** world`+0xac8`. (high for what the flag does; the conditions in its callers are open)
  - It is set by `0x25ee00` ("poppet/pause") and cleared by `0x25ef40` ("poppet/unpause").
  - While it is set:
    - every object carries a pause bit;
    - the step still runs and the game frame and sync checks go on;
    - the simulation frame (world`+0x4d0`→`+4`) stops (`0x255438`);
    - `0x19f580` is told not to simulate.
  - Callers that pause:
    - `0x2651d0`, the per-step lockstep work;
    - `0x25c1f0`, level and mode setup (strings "RGAME_is_pod", "RGAME_mode");
    - `0x4d3c00`.
  - Callers that unpause:
    - `0x2651d0`;
    - `0x25c1f0`;
    - `0x25e960`, beside the "pod/pod_comps_startup" and "pod/pod_comps_shutdown" strings;
    - `0x101340`.

## 5. Ranked causes of a held world while the connection is up

The ranking assumes what the logs show: on the held game, sync reports flow both ways and its own sync checks go on.
That rules out the transport stalling. A class-0 stall would stop `DIVERGENCE_DATA`. A class-1 stall or a closed stage
gate would stop the frames and with them the sync checks.

1. **The world is paused on the held game only.** (medium)
   - World`+0xac8` gives exactly the logged picture: frame numbers advance, sync checks continue, players' matrices
     stay fixed, while the other game plays on.
   - A pause or unpause run outside the lockstep, from the level and mode setup or the Pod computer
     (`0x25c1f0`, `0x4d3c00`, `0x25e960`, `0x101340`), happens on one game only.
   - It is sensitive to **timing**. The relayed game gets its first frames late: up to 4 s are lost before the relay
     takes over, then they arrive in a burst and are caught up 3 per rendered frame. So it reaches the post-load steps
     at a different point relative to its own local load and UI events than the host does.
2. **Inputs that bind to no player.** (medium-low)
   - `0x248a60` matches each input entry's player id against the controller records (game`+0x3c0`, id at `+0x108`)
     and skips unmatched entries silently.
   - If the held game rebuilt its records after the load with other ids, or fewer players, every input is ignored.
   - Support ticket 34's 15 Nov log (1 player against 2 at the first difference) fits this.
3. **Player-list messages reordered against frames.** (low, untested)
   - Player changes travel in class 0 and frames in class 1. Each class is in order, but there is no order between
     the two.
   - If a player change takes effect when it arrives rather than at a frame number, a delayed relay path can apply it
     at a different frame on each game.
4. **Transport faults** (low for the hold as logged; worth ruling out live):
   - datagrams from an address that doesn't match the registered peer are dropped (`0x378b60`);
   - datagrams over 1600 bytes are lost;
   - a message whose try budget runs out leaves an id gap that stalls its class for good.
   - A **dropped first packet** alone is recovered: acks plus resends, and the receiver waits for the missing id.
     It turns into a permanent stall only if the sender gives the message up (rule not read).

## 6. What a live x64dbg check should watch (both games, log-only breakpoints)

1. **Paused or unbound?** At `0x256d9a`, log the world's game frame and simulation frame (world`+0x4d0`→`+0`, `+4`).
   - If the simulation frame stops while the game frame runs, the world is paused (cause 1).
   - Otherwise check inputs (cause 2).
2. **Who pauses.** `0x25ee00` and `0x25ef40`, with the caller (`[rsp]`), around the load into the Pod.
3. **Input binding.** At `0x248a60`, log the entry count and the first ids. Count hits of `0x4b77f0`, the input being
   applied. Entries arriving while `0x4b77f0` never runs means the ids are unbound.
4. **Steps and gates.** Hits per second at `0xb2aa`, the result of `0x3ae640`, the result of `0x371cd0` with
   `DAT_0130d5e0+0x24c/+0x250`.
5. **Transport.**
   - Datagrams accepted per peer (`0x3795b0`) against the `recvfrom` returns in `0x378b60`.
   - The next ids at peer`+0x50` and `+0x68`, and the waiting count at peer`+0x270` (growing means a stall).
   - Drops: `0x34e9f0`, and `0x377b20` reaching state 5.

## Open questions

- The resend interval and give-up rule (`0x37f040`, the callers of `0x37de30`, the try budget).
- Which host broadcast kind carries `COMBINED_INPUTS`, and its connection-phase threshold.
- Who sets the controller record id (`+0x108`) and the world player's id, and whether either depends on join or load order.
- What the callers of the world pause check before they pause or unpause.
- Who consumes `LOADED_LEVEL` (its registered handler discards it).
- Whether the player-list messages carry a frame number.
- In LBPPC's network code (not this ticket):
  - whether the type-6 socket keeps datagram boundaries over the relay;
  - whether relayed datagrams carry the peer's registered address and port;
  - what MTU `sceNetCtlGetInfo(3)` reports.
