# Upstream network fixes since LBPPC's copies

Research for the ticket "What shadPS4 and shadNet fixed in signaling, P2P and relay since LBPPC's copies" (map:
"Map: online co-op that holds together in LBPPC"), 7 December 2026.

What was compared:
- **shadPS4:** LBPPC's copy is [v.0.20.0](https://github.com/shadps4-emu/shadPS4/tree/v.0.20.0)
  (`529ceb3`, 14 Oct 2026). It was compared with `main` at
  [`ee3d2d2a`](https://github.com/shadps4-emu/shadPS4/commit/ee3d2d2aa078d7970f2cfae466f6a04a90771d30) (7 Dec 2026).
- **shadNet:** LBPPC's server is
  [`75edbf0`](https://github.com/shadps4-emu/shadNet/commit/75edbf02b42ce70572f498147c999a52713be089) (29 Oct 2026).
  It was compared with `main` at
  [`a53dad5`](https://github.com/shadps4-emu/shadNet/commit/a53dad52ae04aba321e62bcff8dc3743ba3e4814) (16 Nov 2026).

## Answer

- **Upstream fixed nothing in signaling, NAT traversal, P2P transport, relaying, handshake timeouts or packet loss
  since LBPPC's copies.**
  - **shadPS4:** 243 commits since `529ceb3`. 26 of them touch the vendored paths, and none of those touches the
    files that do this work: `signaling_handler.*`, `np_signaling_transport.*`, `np_signaling_state.*`,
    `np_matching2_signaling.*`, `np_matching2_mm.cpp`, `net_p2p.*`, `p2p_transport.*`, `p2p_tcp.*`, `net_upnp.*` and
    `host_net.*` are byte for byte what LBPPC started from.
  - **shadNet:** 12 commits since `75edbf0`, all web API, profiles and avatars, site and stats work. None touches
    `stun_server.*` or matching.
- **There is no upstream relay or TURN.**
  - **shadNet:** its UDP side is still the STUN server, which only discovers endpoints; its own
    [signaling.md](https://github.com/shadps4-emu/shadNet/blob/main/documentation/signaling.md) says "endpoint discovery
    only".
  - **shadPS4:** has no relay code.
  - **Pull requests:** no open PR in either repo adds one.

  So LBPPC's relay patch has nothing to compete with, and it applies to shadNet's `main` unchanged.
- **One upstream fix is worth bringing over:** shadPS4
  [PR 5679](https://github.com/shadps4-emu/shadPS4/pull/5679). It holds matching2 callbacks until the request function
  has returned, so the game always has its request ID before the answer comes.
  - **Where it can help:** matching2 goes over TCP to shadNet, whether the game is direct or relayed. So it can't
    explain why the held game was the relayed one. It fits "stuck joining a friend" (support tickets 49, 99), but that
    is not proven.
  - **Why before the rig:** on the co-op rig's local shadNet the answer comes back fastest, so the race is widest
    there. Port it before building the rig.
- **Two small shadNet web API fixes may bear on joining.** LBP3 makes its own web API calls, so its request bodies
  reach shadNet's session and invitation routes.
  - [PR 60](https://github.com/shadps4-emu/shadNet/pull/60): JSON bodies with a byte-order mark or trailing NULs or
    whitespace are accepted.
  - [`30caf9d`](https://github.com/shadps4-emu/shadNet/commit/30caf9d): an invitation's recipients may be numbers.

  Whether LBP3's bodies hit either case is not known (see the shadNet table).
- **Everything else** upstream changed is either never called by LBP3 or not about co-op.
- **LBPPC is ahead of upstream on the signaling path.** Its own fixes are not upstream: the handshake timeout, replying
  to where a packet came from, the LAN address in STUN pings, and the relay. Since upstream left those files alone,
  nothing there would conflict.

## How this was checked

- **Commits:** partial clones of both repos in a scratch folder, then `git log 529ceb3..main` on the vendored paths
  (`src/core/libraries/{net,network,np}`, `src/core/net`, `src/shadnet`).
  - `git diff --name-only` covered network-looking files outside those paths. The only one is `emulator_settings`, for
    the new `enable_device_discovery` setting.
  - Commit messages were grepped for signal, p2p, relay, NAT, UPnP, matching, UDP and socket.
- **Pull requests:** searched for "relay", "signaling", "p2p" and "matching", open and closed.
- **shadNet branches and forks:**
  - `staging` and `production` are not ahead of `main`.
  - `request_body_as_json` is web API only.
  - Its forks were listed but not searched.
- **"In LBPPC?"** was judged against the vendored tree `gpu/bbnet/vendor/shadps4`, compared file by file with `529ceb3`
  (line endings ignored). `vendor-changes.diff` alone was not enough: it doesn't list every LBPPC change. For example,
  `netctl.cpp`, `net_ctl_obj.cpp`, `net_resolver.cpp`, `net_upnp.cpp`, `server_probe.cpp` and `shadnet.proto` carry
  `lbppc:` changes that aren't in it.
- **Calls LBP3 makes:** `src/import_names.inc`.
- **Port cost:** each upstream commit was dry-run (`patch -p2 --dry-run`) on a copy of the vendored tree. LBPPC's
  shadNet patches were applied in `server/linux/README.md` order to shadNet's `main`.
- **Fixes from before 14 Oct are already in LBPPC.** These were merged before `529ceb3` and are its ancestors:
  - [PR 5236](https://github.com/shadps4-emu/shadPS4/pull/5236) "Major net rewrite"
  - [PR 5337](https://github.com/shadps4-emu/shadPS4/pull/5337) "always answer the offer"
  - [PR 5354](https://github.com/shadps4-emu/shadPS4/pull/5354) "added matching delay"
  - [PR 5360](https://github.com/shadps4-emu/shadPS4/pull/5360), the `signaling_info` setting removed

## shadPS4 since 529ceb3

Relevance means relevance to co-op: a world held after a load into the Pod, the relay and its delay, or joining.

| Upstream | What it fixes | In LBPPC? | Relevance | Port cost |
|---|---|---|---|---|
| [PR 5679](https://github.com/shadps4-emu/shadPS4/pull/5679) ([`62dc5d40`](https://github.com/shadps4-emu/shadPS4/commit/62dc5d40), 9 Nov) "pause callbacks until function returns" | The matching2 request functions hold the event dispatcher (`DispatchHold`) until they return, so a guest callback never runs before the caller has its request ID. | **No.** LBPPC's dispatcher fires an answer as soon as shadNet's reply is in (`fire_at = now`), possibly before the game's call has returned. | **Possible, for joining.** LBP3 imports 11 of the guarded calls: CreateJoinRoom, JoinRoom, LeaveRoom, SearchRoom, SetRoomDataInternal and External, SetRoomMemberDataInternal, KickoutRoomMember, GetWorldInfoList, ContextStart and ContextStop. The race doesn't depend on direct or relay, so it doesn't explain the relayed side being held. It fits a join that never completes, if LBP3 drops an answer whose ID it hasn't stored yet (support tickets 49, 99); unproven. The race is widest with a local shadNet (the rig). | **Low.** 49 lines in `np_matching2.cpp` and `np_matching2_internal.cpp`/`.h`, which LBPPC hasn't changed. Applies cleanly (dry run, not built). Upstream left out `sceNpMatching2SignalingGetPingInfo`, which LBP3 calls. It queues its answer from inside the call (`np_matching2.cpp`, around line 1093), so give it the same one-line hold. |
| [PR 5676](https://github.com/shadps4-emu/shadPS4/pull/5676) ([`20f91965`](https://github.com/shadps4-emu/shadPS4/commit/20f91965), 27 Nov) "fix for p2p broadcast" | A PS4 P2P broadcast header was read as a 2-byte port. It is now read as a 1-byte source vport and a 1-byte destination vport. Only broadcasts that can't be read are logged. | **No** (`p2p_codec.cpp` is as in 529ceb3). | **None between two LBPPC games.** shadPS4 never sends broadcast packets (its codec only encodes datagrams, streams and signaling), so only a real PS4 on the LAN would. Nothing shows that LBP3 sends them. Rig check: the warning "P2P broadcast packet received (layout assumed; ...)" (`net_p2p.cpp`) never appears. | **Low.** 10 lines in `p2p_codec.cpp`/`.h`, applies cleanly. Only if that warning shows up. |
| [PR 5638](https://github.com/shadps4-emu/shadPS4/pull/5638) ([`98ef621d`](https://github.com/shadps4-emu/shadPS4/commit/98ef621d), 5 Nov) netctl: unregister callbacks, no repeated state events | `sceNetCtlUnregisterCallback` (and the NpToolkit version) work. `CheckCallback` calls a callback only when the state changed. | **Partly.** LBPPC's `sceNetCtlCheckCallback` already calls back only on a change (its sign-in-failure change), but `sceNetCtlUnregisterCallback` is still a stub. A callback LBP3 unregistered is still called when the sign-in state flips. | **None for co-op.** These are network up/down events at sign-in. LBP3 imports both calls. | **Low to medium.** One hunk each in `net_ctl_obj.cpp` and `netctl.cpp` conflicts with LBPPC's sign-in-failure change, so they merge by hand. |
| [PR 5699](https://github.com/shadps4-emu/shadPS4/pull/5699) ([`b97bafa3`](https://github.com/shadps4-emu/shadPS4/commit/b97bafa3), 12 Nov) GetRoomMemberDataInternal | Returns only the INTERNAL_1 attribute, and uses the old event ID for games built with SDKs before 4.00 (for Minecraft). | No | **None.** LBP3 doesn't import `sceNpMatching2GetRoomMemberDataInternal`. | Skip. It would apply, but needs `common/elf_info.h` from the glue. |
| [PR 5437](https://github.com/shadps4-emu/shadPS4/pull/5437) ([`f68923fe`](https://github.com/shadps4-emu/shadPS4/commit/f68923fe), 19 Oct) | `sceNetGetSockInfo` reports `recv_queue_length` | No | **None.** LBP3 doesn't import `sceNetGetSockInfo`. | Skip |
| [PR 5610](https://github.com/shadps4-emu/shadPS4/pull/5610) ([`e34a5958`](https://github.com/shadps4-emu/shadPS4/commit/e34a5958), 4 Nov) | Kernel `fcntl`/`dup`/`dup2` on network sockets | No | **None.** The kernel is LBPPC's own runtime, and LBP3's sockets go through `sceNet*`. | Skip |
| [PR 5438](https://github.com/shadps4-emu/shadPS4/pull/5438) ([`3eecea94`](https://github.com/shadps4-emu/shadPS4/commit/3eecea94), 26 Oct) | Answers PS4 device discovery on UDP 987, off by default | No | **None** (Remote Play and companion app discovery) | Skip |
| [PR 5781](https://github.com/shadps4-emu/shadPS4/pull/5781) ([`15b53eb8`](https://github.com/shadps4-emu/shadPS4/commit/15b53eb8), 29 Nov) memory manager rewrite | In np: only the caller address in logs and the signaling heap's address type | n/a | None | Don't port (needs upstream's memory API) |
| [PR 5808](https://github.com/shadps4-emu/shadPS4/pull/5808) ([`980cf4fd`](https://github.com/shadps4-emu/shadPS4/commit/980cf4fd), 2 Dec) cleanup | Renames the NP STUN error codes; one return code in `np_signaling_helpers.cpp` | n/a | None | Skip |

**Not network or co-op** (the rest of the 26 commits):
- np_auth rewrite and its revert (PRs 5390, 5490, 5551)
- score and ranking (PRs 5537, 5552, 5677)
- web API 2 push events (PRs 5605, 5694)
- game custom data (PRs 5588, 5746)
- entitlements (PR 5671)
- profile dialog (PR 5721)
- trophies, notifications and music (PRs 5500, 5757, 5392)
- HTTP headers and per-game host overrides (PRs 5388, 5722)

Upstream's client now has `GetAuthorizationCode` as shadNet command 42, the same ID LBPPC's own copy uses.

**Open shadPS4 PRs** in these areas: netctl access points (PR 5439), resolver host overrides (PRs 5362, 4682) and
HTTP/2 (PR 5375). None is about signaling, P2P or relaying.

## shadNet since 75edbf0

| Upstream | What it changes | In LBPPC? | Relevance | Port cost |
|---|---|---|---|---|
| [`0765348`](https://github.com/shadps4-emu/shadNet/commit/0765348) "Parses a request body (or multipart part) as JSON" ([PR 60](https://github.com/shadps4-emu/shadNet/pull/60)), 12 Nov | Web API JSON bodies, including the invitation-request part of a session invitation, are parsed by `ParseJsonBody`. It drops a leading byte-order mark and trailing NULs or whitespace, which `QJsonDocument::fromJson` rejected ("Malformed ... JSON", 400). | No | **Possible, for joining; unverified.** LBP3 sends its own web API requests (`sceNpWebApiSendRequest`). If any of its bodies end in a NUL, LBPPC's server refuses them. Most joins work, so most bodies don't. Rig check: shadNet's log has no "Malformed" web API errors. | **Low.** An 18-line helper in `webapi_routes_common.h` and the `fromJson` calls it replaces. On LBPPC's patched server its `webapi_routes_session.cpp` hunks apply (with an offset). The identity and game custom data hunks don't, because those routes came in `30caf9d` and `5ec8b4c`; drop them. |
| [`30caf9d`](https://github.com/shadps4-emu/shadNet/commit/30caf9d) "ue4 fixes", 9 Nov | A session invitation's `to` list may hold account IDs as JSON numbers. Before, a number was skipped, and an invitation with no recipient left was refused (400). It also adds identity routes. | No | **Unlikely.** shadPS4's own invitation code sends online IDs as strings. LBP3's own bodies were not seen. Rig check: shadNet's "invite resolve entry" lines. | **Low.** The session change is one line and applies. Leave out the identity routes and `version.cpp`. |
| [`5ec8b4c`](https://github.com/shadps4-emu/shadNet/commit/5ec8b4c) game custom data API ([PR 58](https://github.com/shadps4-emu/shadNet/pull/58)); [`2b74399`](https://github.com/shadps4-emu/shadNet/commit/2b74399) communication restriction endpoint ([PR 59](https://github.com/shadps4-emu/shadNet/pull/59)) | New web API routes (game custom data moves the multipart parser into `webapi_multipart.h`) | No | None (LBP3 doesn't import the game custom data calls) | Not needed |
| [`06195ee`](https://github.com/shadps4-emu/shadNet/commit/06195ee) profiles and avatars ([PR 61](https://github.com/shadps4-emu/shadNet/pull/61)); [`c676563`](https://github.com/shadps4-emu/shadNet/commit/c676563), [`1c64b8c`](https://github.com/shadps4-emu/shadNet/commit/1c64b8c), [`4193bf6`](https://github.com/shadps4-emu/shadNet/commit/4193bf6), [`93c1d44`](https://github.com/shadps4-emu/shadNet/commit/93c1d44), [`4d59e18`](https://github.com/shadps4-emu/shadNet/commit/4d59e18) site, member and stats API; [`b38cf17`](https://github.com/shadps4-emu/shadNet/commit/b38cf17), [`a53dad5`](https://github.com/shadps4-emu/shadNet/commit/a53dad5) versions | Website, profiles, stats | No | None | Not needed |

- **No shadNet commit since `75edbf0`** touches `stun_server.*`, the matching commands, signaling, timeouts or packet
  handling. The only open PR is HTTP/2 ([PR 51](https://github.com/shadps4-emu/shadNet/pull/51)).
- **LBPPC's patches on shadNet's `main`,** applied in README order:
  - `lbppc-shadnet.patch` (the relay) applies unchanged.
  - The random, tokens and accounts patches apply.
  - `lbppc-shadnet-security.patch` has one rejected hunk: its `#include "lbppc_names.h"` line at the top of
    `admin_api.cpp`, whose context changed. It is a one-line fix by hand.

  There is no network reason to move the server; the two web API fixes above can be taken alone.

## LBPPC's own changes that upstream lacks

These come from `vendor-changes.diff`. The list is not complete: the vendored signaling and P2P files also differ from
`529ceb3` in places the diff doesn't record (`np_signaling_state.cpp`, for one), and those were not read here. Upstream
never changed these files after `529ceb3`, so they would carry over to a newer base as they are.

- **Handshake timeout:** timed from the first handshake (`handshake_start_us`). Upstream still times from the last
  resend, which moves with every resend, so it never gives up.
- **Return address:** handshake and control packets are answered at the address they came from, not the address the
  sender reports for itself (`mapped_addr`).
- **LAN address:** the LAN address goes in STUN pings (`Transport::LocalAddr`), for two players behind one router.
- **The relay:** the SMRL relay. The client came with the Bloodborne PC port 1.9.5 import (`d04c7d9`); the server is
  `lbppc-shadnet.patch`.
- **Notification 100 (`SignalingHelper`):** the client handles "a player wants to connect, send to them first" (also
  from the Bloodborne PC port), but neither shadNet's `main` (its notification types end at 19) nor LBPPC's server
  patches ever send it. On LBPPC's server that nudge never arrives. This bears on the map's "fewer pairs on the relay":
  the server half of that hole punch doesn't exist.

## Leads outside this ticket

- **The Bloodborne PC port:** the relay framing and notification 100 came with its 1.9.5 import. That port is now at
  1.9.8.8 (6 Dec 2026, [Supermedo/bloodborne_pc](https://github.com/Supermedo/bloodborne_pc)). Its network changes
  since 1.9.5 were not looked at.
- **Matching2 stubs:** `sceNpMatching2GrantRoomOwner`, `JoinLobby`, `LeaveLobby` and `GetLobbyInfoList` are
  imported by LBP3 and are stubs, in LBPPC and upstream alike. They return OK, give no request ID and never call back.
  If LBP3 waits for one of those answers (for example when the host leaves and ownership should pass), it waits
  forever. This may bear on "partner leaves seconds after joining".
- **The relay's lookup:** for each relayed packet, LBPPC's relay scans the whole `udpExt` map to find both players.
  shadNet's docs say entries are never removed until a restart. That is cheap at today's player counts. If the relay
  delay (support ticket 112) points at the server, a lookup by address would remove it.

## What to bring over, ranked

1. **[PR 5679](https://github.com/shadps4-emu/shadPS4/pull/5679)** (`DispatchHold`), plus the same hold in
   `SignalingGetPingInfo`: on the `netcode` branch, before the co-op rig. Small and clean, and it removes a race that
   the rig's local shadNet makes likely.
2. **shadNet [PR 60](https://github.com/shadps4-emu/shadNet/pull/60)** (lenient JSON bodies), its common and session
   hunks only, in LBPPC's shadNet patch. Cheap insurance for joining. Take it now, or once the rig's shadNet log shows a "Malformed" web API
   error. [`30caf9d`](https://github.com/shadps4-emu/shadNet/commit/30caf9d) (numeric recipients) only if an "invite
   resolve entry" line shows a number.
3. **[PR 5638](https://github.com/shadps4-emu/shadPS4/pull/5638)** (netctl unregister): optional cleanup, merged by
   hand. Not co-op.
4. **[PR 5676](https://github.com/shadps4-emu/shadPS4/pull/5676)** (broadcast layout): only if the "P2P broadcast
   packet received" warning ever appears in a log.
5. **The rest:** skip. Nothing upstream addresses the held world, the relay switch or relay delay; those stay LBPPC's
   own work.
