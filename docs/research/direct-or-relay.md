# How LBPPC's games choose a direct path or the relay today

Research for the map "Online co-op that holds together in LBPPC" (ticket "How LBPPC's games choose a direct path
or the relay today"), 2026-12-07. Reading only: no runs, no servers.

Sources:

- The client at `origin/main` e8e231a. Paths under `gpu/bbnet/vendor/shadps4/` are shortened to `core/...` and
  `shadnet/...`. `gpu/bbnet/vendor-changes.diff` shows which parts are LBPPC's: the relay, the 4 s switch, the LAN
  address in STUN pings, "reply where the packet came from", and the connect-request handler.
- The server is upstream shadNet at 75edbf0 plus `server/linux/shadnet/patches/*.patch`.
  `server/linux/README.md:103-106` says this is what a reachable server builds. What play.lbppc.com runs was not
  checked. Upstream files are cited as `shadNet@75edbf0 src/...`, which is
  `https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/<path>`. Of LBPPC's five
  shadNet patches, only `lbppc-shadnet.patch` touches signaling or the relay. The other four change accounts, the
  database and tokens.

## Gist

- **Which addresses are exchanged.** Each game learns one address for the other: the public IP and port that
  shadNet saw its STUN pings come from (`udpExt`). The LAN address the client puts in every STUN ping is thrown away
  by this shadNet. The UPnP-mapped port is never told to anyone. After that, a game answers whatever address and
  port a packet actually came from.
- **Hole punching.** There is no coordinated punch. The initiator resends its Offer every 500 ms for up to 30 s. The
  other game sends nothing until the initiator's one activation request has got through its router, or until its own
  game activates the initiator. The client has a handler for shadNet's "a player wants to connect" notice (100), but
  this shadNet never sends it.
- **What triggers the relay.** A game relays a peer when it has had no handshake packet from that peer within 4 s of
  its own first Offer. The check runs only before the connection is established. The decision is one-sided: the
  other game finds out only when a relayed packet arrives, and from then on it relays too.
- **Keyed by IP, and permanent.** The relay is chosen per IPv4 address, for every packet to that address, for the
  rest of the game process. Every player behind that address is relayed, other pairs follow when they receive a
  relayed packet, and nothing ever switches a pair back to direct.
- **Two players behind one router without hairpin NAT** are always relayed: the server never gives out the LAN
  address.
- **The relayed game held after a load** (not proven, ranked in section 8). Most likely: a burst lost on the server
  leg in the host-to-joiner direction. The relay runs on the server object's thread with default socket buffers and a
  scan of every endpoint for each packet, and its send result is not checked. LBP3 is already known not to recover
  from game messages lost while the Pod loads (`core/net/p2p_transport.h:67-70`). Next: packets made 11 bytes larger
  by the relay header, which can push them past the MTU. Once a pair is relayed, both games send through the relay;
  "the held game was the relayed one" equally reads "the held game was the joiner".

## 1. What the two games exchange

| Address | Where it comes from | Who uses it |
|---|---|---|
| Public IP:port as shadNet sees it (`udpExt`) | Each STUN ping. The client sends one every 5 s (`core/libraries/np/signaling_handler.cpp:40,1400-1405`, `PublishSignalingInfo` `:206-227`) from its single P2P UDP socket. The server stores the sender's address (`shadNet@75edbf0 src/stun_server.cpp:64-88`). | Returned by `RequestSignalingInfos` (`shadNet@75edbf0 src/cmd_matching.cpp:1187-1247`). The fallback is a room member's stored address, which is that member's `udpExt` or, with none, its TCP address with port 0 (`:391-404`). The client refuses port 0 (`np_matching2_mm.cpp:1486-1488`). The client asks for it before it first sends (`signaling_handler.cpp:835-837` via `core/libraries/np/np_matching2/np_matching2_mm.cpp:1437-1499`, which waits up to 5 s, `:1467`). The relay matches on it (section 4). |
| LAN address | `ping.local_ip = LocalAddr()` (`signaling_handler.cpp:219`, `np_matching2_signaling.cpp:68`), which is the address of the local end of the shadNet TCP connection (`np_matching2_mm.cpp:827-831`). | Nobody. The server ignores it (`shadNet@75edbf0 src/stun_server.cpp:64-88`; `documentation/signaling.md:81` lists the stored fields), and no LBPPC patch changes that. The comment at `core/libraries/np/np_signaling/np_signaling_transport.h:33-34` ("shadNet hands it to players behind the same public IP") does not hold for this server. The ping has no LAN port either (`np_signaling_state.h:31-35`). |
| UPnP-mapped port | The router is asked to forward the bound P2P port, with the same number outside and inside (`core/libraries/net/net_upnp.cpp:127-147`; `net_kernel.cpp:107-118`). The port is random, because run.py sets `BB_P2P_PORT=0` (`run.py:498`). UPnP is off in the game code by default (`gpu/bbnet/include/core/emulator_settings.h:60`) and switched on by run.py for shadNet sign-in (`run.py:499-501`). | Nobody is told it. Handshake and control packets carry `mapped_port = 0` (`signaling_handler.cpp:488,524,540`), and `GetExternalPort` has no caller. The forward only helps if the router happens to send the game's outgoing packets from that same port, so that it equals `udpExt`. |
| `mapped_addr` in handshake and control packets | The sender's public IP from its STUN echo (`signaling_handler.cpp:487,523,539`). | Only as a fallback when the source address is 0 (`:935,950,1098,1106`), except in ActivationAck, where it overwrites the stored address while keeping the old port (`:1159-1161`). |
| Source address of each packet received | The UDP source address. For a relayed packet it is the address in the relay header, that is the sender's `udpExt` (`core/net/p2p_transport.cpp:428-434`; patch `lbppc-shadnet.patch:123-131`). | LBPPC change: the stored peer address follows it on Offer, Accept and ActivationRequest (`signaling_handler.cpp:933-936,950-951,1106-1107`). The library gives the game that stored address once the connection is established (`np_signaling_state.cpp:425-438`). The game puts the UDP port of its destination in its own sockaddr (`net_translate.cpp:224-233`). Presumably it takes it from that answer: LBP3's own code was not read. |

Which path LBP3 uses is inferred, not read. LBP3 imports both `sceNpSignalingActivateConnection` (Sig1) and the
Matching2 room calls (`src/import_names.inc:328-363,391`). LBPPC's patch notes that LBP3 sends shadNet no command that
leads with its NP Communication ID (`lbppc-shadnet.patch:35-38`), which points to Sig1, with no Matching2 rooms on
shadNet. Either way the answer below holds: the Matching2 path (`StartMatching2`, `signaling_handler.cpp:1711-1783`)
uses the same peer transports, the same 4 s switch and the same relay. The log answers it: the info line
`result: ... peer='...' rc=... connId=...` (`np_signaling.cpp:312-316`) is written on each PC that calls
ActivateConnection.

## 2. The sequence and its timing

1. Game A calls ActivateConnection(B), which reaches `ActivateSig1` (`np_signaling.cpp:311`,
   `signaling_handler.cpp:1516-1652`). A transport is created with no address yet, in state SendingOffer
   (`:401-420`), and an activation is queued (`:1627`).
2. The activation thread asks shadNet for B's address (`:835-837`). If B has no `udpExt` entry yet, it asks again
   after 0.25, 0.5, 1, 2, 4 and 8 s, then every 10 s, and gives up after 12 tries (`:803-857`). Once it has an
   address, it sends **one** ActivationRequest (`:880`) and the first Offer (`:884-885`). The first Offer starts A's
   handshake clock (`:501-503`).
3. A's signaling thread runs every 5 ms (`:1383-1410`). Its `StepPendingConnections` resends the current handshake
   every 500 ms (`:1353-1358`, `kMatching2StepInterval` `:37`) and gives up 30 s after the first send (`:1336-1342`).
4. B reacts only to A's ActivationRequest. B checks join consent first: friend, `LBPPC_JOIN_ALLOW`, or a connection
   B's own game asked for (`:1052-1072`). Anyone else's request is dropped without an answer. If it is accepted, B
   creates its transport at the address the request came from, also in state SendingOffer (`:1095-1110`), and sends
   an ActivationAck there (`:1149-1152,1200-1202`). From its next step B sends its own Offers to A every 500 ms.
   **B ignores A's Offers until it has a transport for A** (`:927-930,944-945`).
5. Offer, Accept, Check and CheckAck run in both directions (`:906-1001`). Each side becomes Established when its own
   Check is answered (`:973-986,723-797`). After that, `SendEchoPings` runs every 1 s (`:263-298`). That keeps the
   NAT mappings open, but nothing checks whether the peer is still there: `kKeepaliveIntervalMs`,
   `kHandshakeConnectTimeoutMs` and `kHandshakeRetransmitMs` (`:41,43,44`) are unused.

## 3. Hole punching

- **Both sides sending at once happens only if both games activate each other** within the window, or in a Matching2
  room, where `StartMatching2` makes every member send Offers (`:1711-1783`). If only one game activates, the other
  sends nothing until the first game's packet has already passed its router (step 4).
- **The server does not help.** The client handles a "player wants to connect" notice (notification 100,
  `shadnet/client.cpp:1353-1367`, `np_matching2_mm.cpp:885-888`) by acting as if that player's activation request
  had arrived. That makes its ack open the router (`signaling_handler.cpp:1654-1679`). shadNet at 75edbf0 has no
  notification 100 (`shadNet@75edbf0 src/protocol.h:93-114`) and no patch adds one. Its own documentation says the
  server keeps no activation intent and leaves hole punching to the client (`documentation/signaling.md:11,95`). The
  code comment `client.h:147` attributes notification 100 to SuperMedo's shadNet.
- **Retries:** every 500 ms for 30 s, from each side that has a transport. **Timing:** a punch between two cone NATs
  works only if the later side starts sending less than about 4 s after the earlier side's first Offer. Otherwise the
  earlier side has already switched to the relay (section 4), and the relay is permanent (section 7).
- **Open: does LBP3's host also activate the joiner?** If it does, and does it soon enough, ordinary routers punch
  through. If not, they relay unless the host's port is forwarded (R1). The `result: ... connId=` line
  (`np_signaling.cpp:312-316`) in both PCs' logs answers it.

## 4. The switch to the relay

The code is `signaling_handler.cpp:1344-1351`. A transport switches when all of these hold:

- it is not yet ACTIVE or Inactive (`:1329-1332`), so an established connection is never checked;
- it is not already relayed and its address is known;
- its own first handshake send was more than 4 s ago (`kRelayAfterUs`, `:42`);
- `last_peer_rx_us < handshake_start_us`, that is no **handshake** packet has come from the peer since then.

  `last_peer_rx_us` is set only by handshake packets (`:919-925`) and by establishing (`:745`). Control packets,
  ActivationAck included (`:1155-1171`), and echo pongs do not count as an answer.

The switch itself does three things:

- logs "No answer from peer ...: connecting through the relay" (`:1363`);
- calls `UseP2PRelayFor(transport.addr)` (`:1365`, `core/libraries/net/net_p2p.cpp:310-314`), which adds the IPv4
  address to `relayed_peers_` (`core/net/p2p_transport.cpp:181-184`);
- resends the activation request, through the relay now, for connections this game asked for (`:1366-1372`).

From then on `SendPacket` wraps every packet to that IP, game data and signaling alike, as `SMRL 02 <dest ip:port>`
and sends it to shadNet UDP 31314 (`p2p_transport.cpp:345-349,367-385`; TCP port + 1, `np_matching2_mm.cpp:847-848`).

**The server** (`lbppc-shadnet.patch:85-88,98-139`) does the following for each packet:

- looks up the sender's ip:port and the destination ip:port among all `udpExt` entries, one by one (`:109-119`);
- drops the packet silently unless both match exactly and are different players (`:120-121`). `udpExt` entries are
  never removed and do not expire (`shadNet@75edbf0 documentation/signaling.md:109`). So the patch's "only between
  endpoints of signed-in players" really means endpoints that have sent STUN pings since the server started;
- rewrites the packet as `SMRL 03 <sender's udpExt>` and sends it with `writeDatagram`, ignoring the result
  (`:123-132`).

The relay socket is the STUN socket. It is a child of the server object and runs on that object's thread
(`shadNet@75edbf0 src/server.cpp:110-114`; `main.cpp` was not read), while each TCP session has its own thread
(`:286-295`). It is bound with default buffer sizes (`src/stun_server.cpp:28-36`).

**One-sided.** Only the side that heard nothing switches. The other side learns from the first relayed packet:
`HandlePacket` adds the source IP to `relayed_peers_` ("answer the way it came", `p2p_transport.cpp:432`) and logs
"its packets come through the relay" once per IP (`:437-445`). Until then it keeps sending direct, and those packets
are lost if that direction is blocked.

As read, those are only signaling packets. The game cannot get the peer's address before Established
(`np_signaling_state.cpp:425-428`), and the switch is only considered before Established. If the switching side's
relayed packets are dropped by the server, the other side never learns, and the attempt ends with DEAD after 30 s.

## 5. Two players behind one public address

- The server gives each player the other's public `P:port` (section 1). The LAN address is not given out.
- **Router with hairpin NAT:** direct works through the router. If the router rewrites hairpinned packets to come from
  its own LAN address, the stored peer address becomes that LAN address. Should that pair later be relayed, its frames
  name a destination the server does not know, and they are dropped (section 9, S3).
- **Router without hairpin NAT:** neither game hears the other. A game that has sent Offers switches 4 s after its
  first one. If both games activated, both switch on their own; if only one did, the other follows the first relayed
  packet (section 4). Either way the pair is relayed through the internet although both sit on one LAN. Both now have `P` in
  `relayed_peers_`, so **every** player behind `P` is relayed from that game for the rest of the process.
- The per-peer traffic log is keyed by IP too (`p2p_transport.cpp:262-271`): two players behind `P` share one
  "Online: peer" line on a third player's PC.

## 6. Three or four players

Each pair runs its own handshake, but the relay key is the IP and is shared by every pair:

- A relay decision toward one player moves every player at that IP onto the relay (`:369`).
- One relayed packet received from IP `P` moves this game's traffic to `P` onto the relay (`:432`). That includes
  pairs that are already established and flowing direct.

So a third player's join can switch an established pair to the relay in the middle of the session. That happens if
the third player shares an IP with one of the others (same household, CGNAT), or if their handshake to someone is
relayed. Under lockstep, one slow or relayed pair slows every player. Support ticket 112 had 3 players and one peer
relayed (`docs/merge/0.2.0-TRIAGE.md:309`).

## 7. Back to direct?

Never. `relayed_peers_` is only ever added to (`p2p_transport.cpp:183,432`) and never erased. It goes away only with
the transport, which `StopP2P` destroys at NP shutdown (`np_handler.cpp:276`). The switch is never reconsidered once
a connection is ACTIVE (`signaling_handler.cpp:1329-1332`), and `PeerTransport::relayed` is reset only for a new
transport (`np_signaling_state.h:163`). Later sessions with the same friend, and anyone else at that IP, are relayed
from their first packet.

## 8. The relayed game held right after a load: hypotheses, ranked

The field data (`docs/support/BUGS.md` "Co-op divergence", `:108-143`; `docs/merge/0.2.0-TRIAGE.md:125`, item O1) is:

- In every pair where the held side's log exists, the held game was the one on the relay.
- It happens right after a load into the Pod.
- The whole world stops stepping while the other player plays on.
- Sync reports keep arriving in both directions, so the link is up.

Two cautions before the list:

- **Relayed means joiner.** Once a pair is relayed, both games send through the relay (section 4). The only
  difference is which one logged "No answer". In the field pairs the relayed side was also the joiner (support
  ticket 7: guest on the relay, host direct), so "held = relayed" is equally "held = joiner".
- **The old queue cause is already fixed in every field build.** The 1 MB per-port queue and its "dropped a game
  packet" line came in 5909142 (2026-11-11). Every release from v0.1.0 contains it, so every field log has it.

BUGS.md says the relay "forwards any size, in order, both ways". That is true of the server code, but not of the
path: see 1 and 2 below. Whether one lost message can hold the world for good depends on what LBP3 waits for
(ticket "What LBP3 waits for before its world steps in online co-op"). `p2p_transport.h:67-70` records that messages
lost while the Pod loaded already left a guest's world taking no input once (2026-11-11).

1. **A burst lost on the server leg, host to joiner.** The Pod load sends a burst from the host to the joiner while
   the joiner loads (`p2p_transport.h:67-70`). Only the relay leg has reasons to lose part of a burst:
   - its socket uses default buffers on the server object's thread (`server.cpp:110-114`; `stun_server.cpp:28-36`);
   - each packet costs a scan of every `udpExt` entry ever recorded, with string building (`lbppc-shadnet.patch:107-119`);
   - send failures are ignored (`:132`).

   A game's own socket has 1 MB of receive buffer (`p2p_transport.cpp:149-151`). This fits all four observations.
   *Check:* in the 10 s window that contains the load, compare the host's "sent ... relayed" increase with the held
   game's "received ... relayed" increase, with "dropped" at 0 on the held side. The server keeps no per-packet
   counts.
2. **Packets too large after the relay header.** The relay adds 11 bytes on both legs (`p2p_transport.cpp:349,370`).
   A packet that fits direct can need IP fragmentation when relayed, and fragments are lost more often. This fits if
   the load-time messages are the largest. *Check:* "largest" on the relayed peer's sent and received lines. What
   separates relay from direct is a size from 1462 to 1472 bytes (1454 to 1464 with PPPoE). Above that, direct
   packets fragment too.
3. **Packets that arrive but are dropped before the game.** A relayed packet carries `from` = the sender's `udpExt`
   (`p2p_transport.cpp:433-434`). If the game's socket is connected to another address of the peer, it is dropped as
   "other peer" (`:487-492`). The same goes for a per-peer key stored under that other address: the decode fails
   (`p2p_codec.cpp:69-75,157-161`) and **no counter shows it**. For a P2P TCP segment it leads to an RST
   (`p2p_transport.cpp:531-570`). This needs the peer's address to have come from a direct packet with another
   mapping (symmetric NAT, CGNAT, hairpin), and the game to open a socket or set a key at the load. For an ordinary
   relayed pair the addresses match, so this ranks lower. *Check:* the held side's "received" keeps rising while
   "queued for the game" does not.
4. **The path changing in the middle of the session** (section 6). This happens only with 3 or more players, or a
   player sharing an IP. It brings a jump in delay and, with 3, the drops in 3. It explains rubber-banding better
   than a permanent hold.
5. **The server dropping everything to a peer whose NAT mapping changed** (S3). That cuts the link completely, which
   contradicts "sync reports keep arriving". Ruled out for the field cases.

## 9. Every way a pair that could connect directly ends up relayed

| | Way | Where |
|---|---|---|
| R1 | Only one game activates, and the server never asks the other to send first (no notification 100). Two ordinary home routers (same outside port for every destination, replies only from addresses already sent to) therefore always relay, unless one side has a working forward. | `signaling_handler.cpp:1034-1152,927-930,944-945,1654-1679`; `shadNet@75edbf0 src/protocol.h:93-114` |
| R2 | The other game activates too, but more than about 4 s after this one's first Offer. Its address lookup can take up to 5 s per try, plus the retry pauses while the peer has no `udpExt` yet. | `signaling_handler.cpp:501-503,1344-1351,803-857`; `np_matching2_mm.cpp:1467` |
| R3 | The single activation request is lost, or join consent drops it (not a friend, and the target's game has not activated them yet). The target then has no transport and ignores every Offer. | `signaling_handler.cpp:880,1366-1372,1059-1072,927-930` |
| R4 | Only handshake packets count as an answer. A side that hears only control packets (ActivationAck) still switches. | `signaling_handler.cpp:919-925,745,1155-1171` |
| R5 | The UPnP forward is missing or does not help. Its outside port is the bound port, but peers are told the port shadNet saw, and the mapped port is never sent. A failed mapping still records the port as mapped. Mapping waits at most 10 s for router discovery, and discovery starts only at sign-in, so a P2P port opened more than about 8 s before sign-in finishes is never forwarded (an inferred ordering; the log shows "UPNP: no IGD, UDP port N is not forwarded"). CGNAT or double NAT: the forward is made on the inner router only. | `net_upnp.cpp:37-41,135-145,149-163`; `np_handler.cpp:377-380`; `net_kernel.cpp:107-118`; `signaling_handler.cpp:488` |
| R6 | Two players share a public IP behind a router without hairpin NAT. The LAN address is sent but discarded. | `signaling_handler.cpp:219`; `shadNet@75edbf0 src/stun_server.cpp:64-88`, `src/cmd_matching.cpp:1194-1219` |
| R7 | The relay sticks to the IP. Once that IP has been relayed for any reason, including a passing one (R2, R3, UPnP not ready yet, a burst of loss in the first 4 s), every later connection to it is relayed. | `p2p_transport.cpp:183,369,432` |
| R8 | The relay spreads. One relayed packet from an IP moves all traffic to that IP onto the relay, established direct pairs included. | `p2p_transport.cpp:432` |
| R9 | A block in one direction relays both: the side that could send direct follows the relay too. | `p2p_transport.cpp:432` |

## 10. Every way the switch can lose, duplicate or reorder the game's packets

| | What | Where |
|---|---|---|
| S1 | **Lost: the one-sided switch.** The other side sends direct until a relayed packet arrives. As read, these are signaling packets only, because game data needs Established. | `p2p_transport.cpp:426-449`; `np_signaling_state.cpp:425-428`; `signaling_handler.cpp:1329-1332` |
| S2 | **Lost: the sender's address changes.** After a switch in the middle of a session (R8), or for any relayed pair, `from` is the sender's `udpExt`. Where that differs from the address the game knows, packets are dropped as "other peer", or their decode fails silently because the key is looked up by address, or a P2P TCP connection gets an RST. | `p2p_transport.cpp:433-434,487-492,531-570`; `p2p_codec.cpp:69-75,157-161` |
| S3 | **Lost: the destination is not known to the server.** A relay frame names the game's destination address. The server drops it silently unless both addresses equal the current `udpExt` entries. The destination can differ when it was learned from a direct packet, when ActivationAck replaced the IP but kept the old port, when it is a hairpin LAN address, or when the peer's NAT has since moved it (each STUN ping updates `udpExt`). One condition was not checked: if LBP3 opens a P2P stream without giving a UDP port, the transport uses 3658 (`net_translate.cpp:231`) while run.py binds a random port, and such packets miss on both paths. | `p2p_transport.cpp:370-374`; `lbppc-shadnet.patch:109-121`; `signaling_handler.cpp:933-936,950-951,1106-1107,1159-1161`; `shadNet@75edbf0 src/stun_server.cpp:85-88` |
| S4 | **Lost: a burst on the server leg** (section 8, item 1). | `shadNet@75edbf0 src/server.cpp:110-114`, `src/stun_server.cpp:28-36`; `lbppc-shadnet.patch:107-119,132` |
| S5 | **Lost: the 11-byte header pushes a packet past the MTU** (section 8, item 2). | `p2p_transport.cpp:349,370` |
| S6 | **Lost or wrapped: packets to an IP that is also the server's.** STUN pings to the server are wrapped too, and the server drops them (the destination is no player). This matters on a one-PC rig, where everything is 127.0.0.1. `udpExt` does not expire, so play continues but the STUN echo stops. | `p2p_transport.cpp:367-369`; `lbppc-shadnet.patch:120-121` |
| S7 | **Duplicated: none found.** Each packet goes either direct or through the relay, never both (`p2p_transport.cpp:367-391`). The activation request resent at the switch (`signaling_handler.cpp:1366-1372`) is handled idempotently (`:1112-1137,742-779`). | |
| S8 | **Reordered: none expected from the switch.** It only goes from direct to relay, so the new path is slower and earlier packets arrive first. It never goes back (section 7). A future switch back to direct would bring this risk. | |

## 11. What a one-PC rig can and cannot show (for the ticket "What a one-PC co-op rig needs for LBPPC")

- **It can show:** the one-sided switch and the "comes through the relay" learning, IP keying, address mismatches it
  is made to have, and loss if `Transport::SetOutgoingLossForTesting` (`p2p_transport.cpp:171-174`) is wired to a
  switch.
- **It cannot show:** NAT filtering, hairpin behaviour, path MTU (loopback is far larger), or burst pressure on a
  busy public server. Those are hypotheses 1 and 2. They need a loss or size knob, or the two-PC "L2 co-op" run.
- **It needs a forced-relay switch.** Both games are the same exe on 127.0.0.1, so blocking one in Windows Firewall
  (the L2 method) does not separate them, and loopback normally bypasses those rules. With the local server also on
  127.0.0.1, a forced relay wraps the STUN pings too (S6).

## 12. Improvement options (cheapest first, nothing decided)

Client (`gpu/bbnet`):

1. **Logs:**
   - say once when a relayed packet exceeds 1461 bytes;
   - count decode failures (key or communication ID) per peer;
   - print ip:port, not only the IP, in "No answer ..." and "comes through the relay";
   - log when an IP joins `relayed_peers_` because of another player.
2. **A forced-relay switch for the rig,** and never wrap packets addressed to the relay server itself.
3. **Key the relay by ip:port, not by IP** (`p2p_transport.h:260`, `.cpp:181-184,369,432`, `net_p2p.cpp:310-314`,
   `signaling_handler.cpp:1350,1365`). This ends R6's spread to other players, R8, the mid-session switches and S6.
4. **Count control packets as an answer, and resend the activation request with each Offer** (R3, R4).
5. **UPnP:**
   - map the outside port to the one the STUN echo reports (`signaling_handler.cpp:90-107`), or advertise the mapped
     port;
   - retry `MapPortAsync` after sign-in if the first try timed out (R5).
6. **Probe direct while relayed, and switch back on a direct answer.** Medium size. Switching back brings the reorder
   risk of S8.
7. **Send Offers both direct and through the relay from the start,** and keep whichever path answers first. Medium
   size. This shortens the 4 s wait and removes the one-sided learning (S1).

Server (LBPPC's shadNet patch; deploying it is Ethan's):

8. **Relay socket:**
   - larger `SO_RCVBUF` and `SO_SNDBUF`;
   - an endpoint-to-player hash instead of the scan;
   - count `writeDatagram` failures and per-pair packets and bytes in the log;
   - possibly its own thread.

   This addresses S4 and the latency behind support ticket 112.
9. **Send the target notification 100 in `CmdRequestSignalingInfos`.** The client already handles it
   (`signaling_handler.cpp:1654-1679`), and this gives cone NATs a real hole punch (R1). Join consent still applies.
10. **The LAN address for players who share a public IP.** Store `local_ip` and return it when the two public IPs
    match. The ping would also need the local port: it has none, and the bound port is random. That is a protocol
    change on both sides (R6).
