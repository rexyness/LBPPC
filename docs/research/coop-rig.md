# What a one-PC co-op rig needs

Research for the wayfinder ticket "What a one-PC co-op rig needs for LBPPC" (map: "Online co-op that holds together in
LBPPC"), 2026-12-07. Read only: nothing was built, started or signed up for. Repo paths are at `origin/main` e8e231a.
Upstream sources are pinned:

- shadNet: [shadps4-emu/shadNet@75edbf0](https://github.com/shadps4-emu/shadNet/tree/75edbf02b42ce70572f498147c999a52713be089), the commit LBPPC's patches apply to.
- Refresh: [v3.7.2](https://github.com/LittleBigRefresh/Refresh/tree/v3.7.2).

## The short answer

- **shadNet runs natively on Windows.** Windows is one of upstream's CI targets: MSVC Qt and clang-cl build
  `shadnet.exe`. This PC already has Visual Studio 2026 with clang-cl, CMake and Ninja. It lacks Qt 6.10, which
  aqtinstall can add. WSL is not needed, and no WSL distribution is installed anyway.
  - **Patch:** apply only `lbppc-shadnet.patch`. It holds the relay and the same-game presence. The other four
    patches are about sign-in and accounts, and one of them refuses every new name unless it gets a names list.
  - **Settings:** `Matching2Enabled=true` and `MatchingUdpPort` = `UnsecuredPort` + 1. Leave TLS off.
- **Co-op needs Refresh.** Without a reachable game server, LBP3 plays offline. The Pod's friends list comes from
  Refresh's `/npdata`, and a friend's room is joined through `/match`.
  - **Lightest setup:** the self-contained `Refresh_for_Windows_x64.zip` (v3.7.2), PostgreSQL from EDB's portable
    zip, and LBPPC's `refreshGameServer.json` with local URLs. No Refresh patch is needed.
- **Two games on one PC need their own data folder (`LBPPC_DATA_DIR`) and their own account.** P2P ports can't
  collide: run.py's `BB_P2P_PORT=0` gives each game a free port. With a fixed port, the second game takes the next
  of 16.
- **The relay can't tell apart things on one IPv4 address.** shadNet, signaling and the transport's connections all
  key peers by address *and* port. Only the client's relay switch (`relayed_peers_`) and the per-peer traffic log
  (`traffic_`) key by IPv4 alone. On a 127.0.0.1 rig, the peer, the shadNet server and the game's own self-wake
  packets all share 127.0.0.1. Once a rig game switches to the relay, its self-wake packets (read from the code, not
  yet seen in a log) and its STUN pings are wrapped as relay frames, and the server drops them. **That can hold a game
  on the rig for a reason the field never has.**
  - **The fix is about 10 lines in `p2p_transport.cpp`:** never relay to the relay server's own endpoint or to this
    game's own port, and key the traffic log by address and port.
  - **Using the LAN address instead keeps self-wake out of it,** but shadNet must then listen on the LAN.
- **A firewall rule can't force one rig game onto the relay.** Both games are the same exe on the same address.
  - **Relay:** a per-game test switch, `LBPPC_TEST_RELAY_ONLY=1`, drops direct packets as a blocking router would.
  - **Loss:** wire the existing, unused `SetOutgoingLossForTesting` to `LBPPC_TEST_P2P_LOSS`.
  - **Delay:** clumsy (WinDivert) on pinned ports. It needs admin rights and a download, and nothing is installed.
- **Script:** write a sibling `lbppc_coop.sh` next to `lbppc_iso.sh` and leave the offline script as it is.
- **Join protection:** make the two test accounts shadNet friends. The join UI needs that anyway. Also set
  `LBPPC_JOIN_ALLOW=<the other name>` on each game, never `*`.

## 1. shadNet on Windows

**Native build, not WSL.**

- **Windows is a CI target.** Upstream CI builds `shadnet.exe` on `windows-2025`:
  - Qt `win64_msvc2022_64` with `qthttpserver` and `qtwebsockets`
  - clang-cl and Ninja
  - `windeployqt6`
  - Source: [build.yml L104-L170](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/.github/workflows/build.yml#L104-L170).
- **The build files cover Windows.** `CMakeLists.txt` needs Qt6 Core, Network, Sql, Concurrent and HttpServer, and
  runs `windeployqt` after the build on Windows ([L19](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/CMakeLists.txt#L19), [L160-L175](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/CMakeLists.txt#L160-L175)).
  The README gives the Windows prerequisites ([README L47-L50](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/README.md#L47-L50)).
- **Submodules:** protobuf and abseil-cpp come as submodules ([.gitmodules](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/.gitmodules)).
- **"Qt 6.10" in `server/linux/README.md:87` is about the Linux machine.** That is the Qt the release binary was
  built with, newer than the distribution's. Installing 6.10.0 with aqtinstall, as the Linux steps do, is the safe
  choice on Windows too.
- **What this PC has:**
  - Visual Studio Community 2026 (18.5, MSVC 14.50), with `VC\Tools\Llvm\x64\bin\clang-cl.exe` and the CMake and
    Ninja that ship with Visual Studio.
  - No Qt, no aqtinstall, no CMake on PATH.
  - WSL 2 is the default, but `wsl -l` lists no distribution.
  - Docker Desktop is installed but has never set up its WSL engine: there is no `%LOCALAPPDATA%\Docker\wsl`.
- **WSL would be the heavier road on this PC.**
  - Windows 10 19045 has only WSL's NAT mode. Mirrored mode needs Windows 11 22H2 ([Microsoft: WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking)).
    So the games would have to reach shadNet at the VM's own address.
  - That page says nothing about UDP through localhost forwarding.
  - WSL's one upside: the server's address would then differ from the games'. That avoids the collision in
    section 3c, but the code fix there is simpler and also covers self-wake.
- **Line endings:** `core.autocrlf=true` is set system-wide here.
  - The patches are LF in git but CRLF in this checkout's working tree (`git ls-files --eol`: `i/lf w/crlf`).
  - The patch's line endings must match the shadNet clone's, or `git apply` fails.
  - Clone shadNet with `-c core.autocrlf=false` (LF), and apply LF copies of the patches, taken from git with
    `git show HEAD:server/linux/shadnet/patches/<name>`.
- **The prebuilt release won't do.** The pre-release the Linux README downloads (2026-11-03) is gone: upstream
  deletes old pre-releases ([build.yml L285-L303](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/.github/workflows/build.yml#L285-L303)).
  The current one (2026-11-16, a53dad5) has a `shadnet-win64` zip, but no release has the relay
  (`docs/online.md:37-39`). The rig must build from source.

**Which patches.**

- **`lbppc-shadnet.patch`: required.**
  - It holds the relay (`HandleRelay`, `server/linux/shadnet/patches/lbppc-shadnet.patch:98-139`).
  - It makes LBP3 players count as being in the same game, which the in-game friends list needs (`:35-45`).
  - It is the patch the map's server fixes will change.
- **The other four: optional, and only with care.** They change sign-in and accounts only (`server/linux/README.md:109-123`).
  - `lbppc-shadnet-security.patch` refuses every new name when `/etc/lbppc/blocked-names.txt` can't be read
    (`lbppc-shadnet-security.patch:452-468`). On Windows, set `LBPPC_BLOCKED_NAMES` to an empty file.
  - It also allows only 3 new accounts per address per 24 hours (`:254`, `:270`). Every rig account comes from
    127.0.0.1.
  - Its PROXY-line hunk only acts on a loopback client whose first bytes are `PROXY ` (`:107-127`). The game's
    first bytes are never that, so it does no harm.

**`shadnet.cfg` settings that matter** (keys and defaults: [config.cpp L101-L106](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/config.cpp#L101-L106)):

| Key | Rig value | Why |
|---|---|---|
| `Matching2Enabled` | `true` | Off by default.<br>- Off, the server starts no UDP listener (no STUN, no relay): [server.cpp L109-L117](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/server.cpp#L109-L117).<br>- Off, the client sets no relay server and no peer resolver: `np_matching2_mm.cpp:841-848, 876-879`. |
| `MatchingUdpPort` | `31314` | Must be `UnsecuredPort` + 1. The client derives the relay/STUN port as the TCP port + 1 (`np_matching2_mm.cpp:847-848`). |
| `UnsecuredPort` | `31313` | Plain TCP. There is no TLS listener in shadNet; TLS on play.lbppc.com is nginx in front (`server/linux/README.md:198-200`). |
| `Host` | `127.0.0.1` | Upstream default. Nothing is exposed to the LAN, and nothing else on the network should reach the rig. |
| `WebApiPort` | `31315` | run.py points `BB_SHADNET_WEBAPI` at `<host>:31315` (`run.py:502-503`). |
| `Matching2MaxUsers` | `0` | No limit. A new account's Matching2 access is `Normal`: the column defaults to 0, which is `Normal` ([database.cpp L330](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/database.cpp#L330), [database.h L51-L54](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/database.h#L51-L54)). Only `Never` is refused ([client_session.cpp L441-L462](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/client_session.cpp#L441-L462)). |

- **TLS stays off on the game side too.** Leave `BB_SHADNET_TLS` unset: the client uses TLS only when it is `1`
  (`gpu/bbnet/vendor/shadps4/shadnet/client.cpp:165-171`). The launcher sets it only for a `tls://` server
  (`launcher/lbppc_launcher.py:3113-3117`, `scripts/online_accounts.py:89-95`).
- **Config files:** copy `worlds.cfg`, `scoreboards.cfg` and `clientversions.cfg` from `server/linux/shadnet/` next
  to `shadnet.exe` (`docs/online.md:35`).
- **Client version:** LBPPC's `clientversions.cfg` refuses only an empty version. run.py always sends one
  (`run.py:497`).

## 2. Does co-op need Refresh?

**Yes.**

- **The docs say so:** "Multiplayer needs both" (`docs/online.md:10`).
- **Without a server, the game goes offline.** Without `LBPPC_SERVER`, its server requests go to Sony's closed
  hosts (`run.py:509-516`). A failed `farc_hashes` makes the PS4 game treat the connection as failed and play
  offline (`gpu/bbnet/vendor/shadps4/core/libraries/network/http.cpp:1898-1899`).
- **The Pod's friends list comes from Refresh.** It shows only the friends in the `/npdata` reply, which LBPPC
  fills from Refresh's empty answer (`http.cpp:1923-1926`).
- **LBP3's matchmaking goes through its own server**, not through shadNet (`lbppc-shadnet.patch:35-37`).
  - A co-op guest sends `/match` updates for the room (`http.cpp:1955-1971`).
  - While Refresh refuses them, "the host's room isn't updated on the server and friends can't join it"
    (`server/linux/refresh/lbppc-refresh-presence-limit.patch:3-7`).

**The lightest local setup.**

- **Refresh:** `Refresh_for_Windows_x64.zip` from [v3.7.2](https://github.com/LittleBigRefresh/Refresh/releases/tag/v3.7.2).
  It is self-contained: `dotnet publish -r win-x64 --self-contained` ([release.yml L30](https://github.com/LittleBigRefresh/Refresh/blob/v3.7.2/.github/workflows/release.yml#L30)),
  so it doesn't need the .NET SDK, though 10.0.203 is installed.
- **No Refresh patch is needed.**
  - The security patch only matters for a server others can reach (`server/linux/README.md:45-49, 77-78`).
  - The presence limit (80 per 5 minutes) is per *account* for a signed-in game: Refresh's `GameUser` is an
    `IRateLimitUser` ([GameUser.cs L9](https://github.com/LittleBigRefresh/Refresh/blob/v3.7.2/Refresh.Database/Models/Users/GameUser.cs#L9)),
    and Bunkum limits by user before address ([RateLimitService.cs L30-L37](https://github.com/PlanetBunkum/Bunkum/blob/main/Bunkum.Core/Services/RateLimitService.cs#L30-L37)).
  - One co-op game sends up to 48 per 5 minutes (`lbppc-refresh-presence-limit.patch:4-5`), so two games on one
    address stay under it.
- **PostgreSQL:** the default connection string is
  `Database=refresh;Username=refresh;Password=refresh;Host=localhost;Port=5432` ([DatabaseConfig.cs L17](https://github.com/LittleBigRefresh/Refresh/blob/v3.7.2/Refresh.Core/Configuration/DatabaseConfig.cs#L17)).
  - None is installed. The lightest is EDB's portable zip: `initdb` and `pg_ctl`, no installer and no service
    ([EDB binaries](https://www.enterprisedb.com/download-postgresql-binaries)).
  - Docker would also work, once Docker Desktop's WSL engine is set up.
- **Settings:** after Refresh's first start (`docs/online.md:18-24`):
  - `db.json`: the connection string.
  - `bunkum.json`: `ListenHost` `127.0.0.1`, `ExternalUrl` `http://127.0.0.1:10061`, `UseForwardedIp` `false`.
  - `refreshGameServer.json`: LBPPC's own (`server/linux/refresh/refreshGameServer.json`), with `WebExternalUrl`
    `http://127.0.0.1:10061` and `GameConfigStorageUrl` `http://127.0.0.1:10061/lbp`.
  - That file already has `UseTicketVerification` false, `EnforcePatchwork` false, the `CustomServerDigest` keys and
    `PermitPsnLogin` true (`:2-7, 21, 25, 28`).
- **The game:** `LBPPC_SERVER=http://127.0.0.1:10061` (`docs/online.md:49-50`).

## 3. Two games on one PC

### 3a. Data folders and accounts

**Each game needs its own data folder.**

- `LBPPC_DATA_DIR` moves everything run.py writes (`run.py:17-21`):
  - `out/`: the prepared game, `host_overrides.json` and `last_run.log`, which is opened `wb` (`run.py:539`).
  - `user/`: saves, toggles, and the GPU caches (`gpu/shim/bbgpu.cpp:298`).
  - `lbppc.ini`.
- Two games in one folder would overwrite each other's log and saves. `LBPPC_USER_DIR` alone (`run.py:357-358`)
  leaves `out/` shared.
- `lbppc_iso.sh` already does this for one game (`D:\RE\lbp3\lbppc\lbppc_iso.sh:12, 36-39`).

**Each game needs its own account.**

- shadNet refuses a second login of an account that is already signed in (code 6, LoginAlreadyLoggedIn:
  `docs/support/BUGS.md:15`).
- The server keys each player's UDP endpoint by name ([stun_server.cpp L84-L88](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/stun_server.cpp#L84-L88)).
- Signaling finds peers by online id (`signaling_handler.cpp:919, 1050`).

**Nothing else is shared.** The game makes no named mutex, pipe or mapping. Its one `CreateFileMapping2` is
unnamed (`src/runtime_memory.c:326`).

### 3b. The P2P port

- **The default is 3658.** `BB_P2P_PORT` overrides it, and `0` means any free port
  (`gpu/bbnet/include/core/emulator_settings.h:63-67`, `net_kernel.cpp:98-106`).
- **Shadnet runs use 0:** run.py sets `BB_P2P_PORT=0` whenever `BB_SHADNET_NPID` is set (`run.py:492-498`). Two
  games then get two free ports by construction.
- **A fixed port falls back:** if it is taken, the next 16 are tried, and the log says
  `UDP port N is in use (another instance?)` (`net_p2p.cpp:97, 113-117, 134-138`).
- **The game's own P2P sockets share that one transport.** They bind as virtual ports on it, and 3658, the
  configured port and the bound port are all accepted (`net.cpp:121-125`).
- **One socket stays a host socket online:** the raw ping socket, which stands in for LBP3's ICMP ping
  (`src/runtime_extra.c:655-658, 688-695, 702-703`). It binds 127.0.0.1 at whatever port the game asks for
  (`:729-737`). Whether LBP3 asks for a fixed one is unknown: see the open questions.
- **UPnP:** with `BB_SHADNET_NPID`, run.py turns it on (`BB_UPNP=1`, `run.py:499-501`). Each game would then ask
  the router to forward its port and prefer the router's external address (`net_kernel.cpp:107-131`).
  - On the rig this changes the user's router for nothing.
  - **Set `BB_UPNP=0` on both games.**

### 3c. Can two games on one IPv4 address tell each other apart?

**Most of the stack keys by address and port.**

| Where | Key | Source |
|---|---|---|
| shadNet: endpoint per player | name → (IP, port), never expires | [stun_server.cpp L84-L88](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/stun_server.cpp#L84-L88), [signaling.md L109](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/documentation/signaling.md#L109) |
| shadNet: peer lookup | name → that (IP, port) | [cmd_matching.cpp L1187-L1247](https://github.com/shadps4-emu/shadNet/blob/75edbf02b42ce70572f498147c999a52713be089/src/cmd_matching.cpp#L1187-L1247) |
| shadNet relay (LBPPC patch) | sender and destination matched on IP **and** port; same player or unknown → dropped | `lbppc-shadnet.patch:107-121` |
| Signaling peers | online id; address and port stored per peer | `signaling_handler.cpp:919, 935-936, 950-951, 1050` |
| Connection by address | address and port | `np_signaling.cpp:564-569` |
| Transport endpoints, TCP connections, the datagram peer filter, P2P keys | family, address, port | `p2p_transport.cpp:55-110, 487-488, 531`; `p2p_codec.h:73` |
| STUN echo vs peer packet | packet size, not address | `signaling_handler.cpp:113-118` |
| **Relay switch, `relayed_peers_`** | **IPv4 only** | `p2p_transport.h:259-260`; set at `p2p_transport.cpp:181-184, 432`; used at `:367-369`; filled by `signaling_handler.cpp:1350, 1362-1365` through `net_p2p.cpp:310-314` |
| **Per-peer traffic log, `traffic_`** | **IPv4 only** | `p2p_transport.h:273`, `p2p_transport.cpp:262-271, 292-293` |

**On a rig where the games reach shadNet at 127.0.0.1, three things share 127.0.0.1.**

- **The peer.** shadNet sees each game at the address it sent from, so each game learns the other as `127.0.0.1:<its port>`.
- **The shadNet server's UDP endpoint**, `127.0.0.1:31314`. It is the relay server and the STUN target
  (`np_matching2_mm.cpp:843-848, 879`).
- **The game's own port.** LBP3 wakes its own threads by sending to `127.0.0.1:3658`. LBPPC keeps the address and
  redirects the port to the game's own P2P port (`src/runtime_extra.c:633-635, 743-749`).
  - **The wake goes through the game's P2P socket.** This is read from the code, not seen in a log: the redirect
    can only deliver it that way. P2P sends have no loopback shortcut and go through `Transport::SendPacket`
    (`guest_net.cpp:1255-1267`, `p2p_transport.cpp:667-687`). Bytes from a plain UDP socket would not decode as a
    P2P datagram and would be dropped (`p2p_codec.cpp:98-102`).
  - The first rig log's `Runtime: game socket (... type 6 ...)` and `Runtime: net send ... 127.0.0.1 port <own port> vport N`
    lines confirm it (`src/runtime_extra.c:683-693`).

**If the games reach shadNet at the LAN address instead,** the peer and the server share the LAN address, but the
self-wake stays on 127.0.0.1. It is then never in `relayed_peers_`, and only the STUN and log problems below remain.
The cost is that shadNet must listen on the LAN (`Host=0.0.0.0`). That exposes it to the network, and Windows may ask
to allow `shadnet.exe` through the firewall.

Trace it from the moment a rig game switches to the relay. That happens when nothing has come from the peer 4 s
after the handshake started (`signaling_handler.cpp:42, 1346-1351, 1362-1365`).

1. **127.0.0.1 joins `relayed_peers_`, and nothing ever removes it.** The other game adds 127.0.0.1 too, on the
   first relayed packet it gets (`p2p_transport.cpp:432`).
2. **Every later send to 127.0.0.1 becomes a relay frame to the server** (`p2p_transport.cpp:367-384`). That
   includes:
   - packets to the peer, which is intended;
   - STUN pings to `127.0.0.1:31314`, sent every 5 s (`signaling_handler.cpp:40, 206-227, 1400-1405`);
   - the game's self-wake packets to its own port.
3. **The server forwards only frames between two different signed-in players** (`lbppc-shadnet.patch:109-121`).
   - A STUN ping framed for `127.0.0.1:31314` matches no player, so it is dropped.
   - A self-wake framed for the game's own endpoint is from and to the same player (`fromNpid == toNpid`,
     `lbppc-shadnet.patch:120`), so it is dropped.

**What that breaks.**

- **Self-wake packets are lost for good** on both games once either one goes relayed. Without them, LBP3 "stayed on
  'Connecting to LittleBigPlanet 3 online' for ever" (`src/runtime_extra.c:633-635`).
  - Whatever LBP3 waits on through them, the relayed run on the rig can stall for a reason two PCs never have. In
    the field, the peer's public address never equals 127.0.0.1.
  - Unfixed, **the rig could show a "held" world that is the rig's own doing.** That is exactly the symptom the map
    is chasing.
- **The keepalive stops.** STUN pings never reach the server again, and the STUN echo stops. That is harmless
  today: the server's entry never expires (signaling.md L109) and the transport's port doesn't change. But it is
  not what the field does.
- **The log loses its signal.** `Online: peer 127.0.0.1` lumps together the peer, the server's STUN echo (every
  5 s) and self-wake traffic.
  - In the direct run, the echo alone keeps "received" moving. That hides `NOTHING RECEIVED in 10 s` from a silent
    peer (`p2p_transport.cpp:296-317`).
  - In the relayed run, the dropped STUN and self-wake frames count as the peer's "relayed" sends.

**The minimal code change.** The relay part changes nothing whenever the peer, the server and this PC have
different addresses, which is every two-PC case. The log part changes the log lines' format everywhere.

**The rig keeps 127.0.0.1, with this change.** Nothing then listens on the LAN, and the self-wake trap is gone.

- **`Transport::SendPacket`** (`p2p_transport.cpp:367`): relay only when `to` is neither the relay server itself
  nor this transport's own port on loopback:

  ```cpp
  const bool own = to.Port() == bound_port_ && (ntohl(in->sin_addr.s_addr) >> 24) == 127;
  if (relayed_peers_.contains(in->sin_addr.s_addr) && !(to == *relay_server_) && !own) { ... }
  ```

  This also helps a player who hosts shadNet on their own PC: a friend relaying to them shares the server's
  address too.
- **`traffic_`:** key it, and `ReportTraffic`'s `last` map, by `Endpoint` instead of the IPv4 address, and print
  the port (`p2p_transport.h:273`, `p2p_transport.cpp:262-323`). Then the peer, the server and self-wake get lines
  of their own, on the rig and in the field.
- **Alternative:** key `relayed_peers_` by `Endpoint` too. That would need `UseP2PRelayFor(addr, port)` and the
  signaling call to pass `transport.port`. It touches 5 files and is not needed for the rig.

## 4. Forcing the relay, adding delay or loss

**No firewall rule can do it here.**

- The two games are the same exe (`lbppc_iso.sh:35-36` runs the checkout's `out/LBPPC-Game.exe`), so a program
  rule hits both.
- Both games are on 127.0.0.1.
- The L2 plan's rule ("block inbound UDP for LBPPC-Game.exe", `docs/support/BUGS.md:304-306`) is for two PCs.
- Windows counts every packet from this PC to this PC as loopback, LAN address included ([WinDivert docs, "Loopback"](https://github.com/basil00/WinDivert/blob/master/doc/windivert.html)).
  Whether Windows Firewall filters loopback at all was not checked.

**What works:**

| Need | Way | Cost |
|---|---|---|
| One game on the relay | New test switch `LBPPC_TEST_RELAY_ONLY=1`: in `Transport::ThreadMain`, before `HandlePacket` (`p2p_transport.cpp:238`), drop any packet whose source is neither the relay server nor this game's own port. Its peer's direct packets then never arrive, so after 4 s it relays (`signaling_handler.cpp:1346-1365`). The peer follows on its first relayed packet (`p2p_transport.cpp:432-445`). | About 5 lines, read once from the environment, off unless set. This is the field's support ticket 7 case: the guest gets no answer and goes to the relay. |
| Loss | `Transport::SetOutgoingLossForTesting` exists but nothing calls it (`p2p_transport.cpp:171-174, 352-360`). Set it from `LBPPC_TEST_P2P_LOSS=<0..1>` in `StartLocked` after the transport is made (`net_p2p.cpp:112-131`). | 2 lines. It drops all of that game's outgoing P2P packets: peer, relay frames and STUN alike. |
| Delay | **clumsy 0.3** ([jagt/clumsy releases](https://github.com/jagt/clumsy/releases)), on WinDivert. It adds lag, drop, throttle, reordering and duplicates, and works localhost to localhost ([clumsy](https://jagt.github.io/clumsy/)). | - Not installed; needs a download and **administrator rights** ([WinDivert docs](https://github.com/basil00/WinDivert/blob/master/doc/windivert.html)).<br>- WinDivert's network layer has no process-ID filter, so pin the ports: `BB_P2P_PORT=3700` on one game. Then filter `udp and (udp.SrcPort == 3700 or udp.DstPort == 3700)` for that game, or `udp.SrcPort == 31314 or udp.DstPort == 31314` for relay traffic only.<br>- Loopback packets are captured outbound only, once each, so tick "Outbound".<br>- Nothing else on this PC should use those ports, so other programs are untouched. |
| Delay, without a driver | A timed send queue in `Transport`. Its wait already uses `EarliestDeadline` (`p2p_transport.cpp:246-260`). | About 30 lines. Only worth it if clumsy is ruled out. |

**Delay matters for the relayed run.** On the rig the relay is one local hop, where the field's goes through a VPS.
A relayed run without added delay tests the relay *path*, not relay *latency* (support ticket 112).

## 5. The run script

**Write a sibling, `D:\RE\lbp3\lbppc\lbppc_coop.sh`, and leave `lbppc_iso.sh` as it is.**

- **Its guard refuses a second game.** `lbppc_iso.sh` refuses while any `LBPPC-Game.exe` runs (`lbppc_iso.sh:25`),
  which protects offline runs.
- **Its state is single-instance:**
  - one marker for "our" games, `-X lbppc_iso` (`:17, 39`), so a second start would claim both PIDs;
  - one `game_pid.txt`, `tag.txt` and `pad.txt` (`:33-34, 41-44`).
- **Online is already possible.** `start` passes any `NAME=value` through (`:36-39`), so online variables are not
  the obstacle.

**What `lbppc_coop.sh` needs:**

- **The same refusal as iso** (`LBPPC.exe`, `lbp3.exe`, or a game it didn't start), and refusal while an iso game
  runs.
- **A server check:** refuse unless `127.0.0.1:31313` and `127.0.0.1:10061` answer, and unless every server
  variable points at 127.0.0.1. Never play.lbppc.com.
- **Per game (`a`, `b`):**
  - its own root (`run-coop-a`, `run-coop-b`), with its own copy of the save, pad file, dump folder and PID file;
  - its own marker, `-X lbppc_coop_a`.
- **Commands:**
  - `up [direct|relay]`: start A, wait for "In the Pod", then start B.
  - `pad <a|b> ...`
  - `shot <a|b> <name>`, through the existing `lbppc_raw2png.py`.
  - `down`: close only its own two games. Copy both `last_run.log` files and `shadnet.log` to `logs/coop_<tag>_{a,b,server}.log`.
- **Accounts:** read the names and passwords from a local file next to it (`coop\accounts.env`). Not in the repo,
  not on the command line.

Where the rig's scripts finally live is the map's own open item. Next to iso is the default because its rules and
helpers are there.

## 6. Join protection

- **The rule.** A connection request is accepted only from (`signaling_handler.cpp:1003-1032, 1052-1070`):
  - a shadNet friend;
  - a name in `LBPPC_JOIN_ALLOW`, comma separated, where `*` means anyone;
  - a player this game connected to itself.
  Anyone else gets `Online: refused a connection from <name>`. See also `docs/online.md:64-72`.
- **Make the two accounts friends; the join UI needs it anyway.** You join through the pause menu's Friends page,
  which lists only shadNet friends (`docs/online.md:52-54`, `http.cpp:1923-1926`).
  - From a shell, sign in once as each account and add the other. A request to someone who asked you is an accept
    (`scripts/online_accounts.py:179-221`).
  - Do it **before** starting the games: the same account can't be signed in twice.
- **Also set `LBPPC_JOIN_ALLOW=<the other name>` on each game.** It covers a friends list that isn't loaded yet when
  the request arrives: the check reads the friends of user 1 at that moment (`signaling_handler.cpp:1025-1030`).
  - Never `*`.
  - The launcher strips `LBPPC_JOIN_ALLOW` (`launcher/lbppc_launcher.py:3082-3084`). run.py, which the rig uses,
    keeps it.

## Setup, step by step

The folder names are suggestions under `D:\RE\lbp3\lbppc\coop`. Nothing here touches the user's LBPPC install,
`D:\Recomps\lbppc-play`, or play.lbppc.com.

1. **Preconditions:**
   - The user's launcher and game are closed, and no iso run is going.
   - The servers listen on 127.0.0.1 only.
   - The games keep `BB_UPNP=0`, so nothing changes on the router.
2. **Qt:**
   - `pip install aqtinstall`
   - `python -m aqt install-qt windows desktop 6.10.0 win64_msvc2022_64 -m qthttpserver qtwebsockets -O D:\RE\lbp3\lbppc\coop\qt`
3. **shadNet source:**
   - `git -c core.autocrlf=false clone --recursive https://github.com/shadps4-emu/shadNet D:\RE\lbp3\lbppc\coop\shadnet-src`
   - `git -C <that> checkout 75edbf02b42ce70572f498147c999a52713be089`
   - `git -C <that> submodule update --init --recursive`
   - `git -C <repo> show HEAD:server/linux/shadnet/patches/lbppc-shadnet.patch > coop\lbppc-shadnet.patch`
     gives the LF copy (the working-tree file is CRLF here).
   - `git -C <that> apply coop\lbppc-shadnet.patch`
4. **Build**, in a Visual Studio 2026 x64 developer prompt:
   - `cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DCMAKE_PREFIX_PATH=D:\RE\lbp3\lbppc\coop\qt\6.10.0\msvc2022_64`
   - `cmake --build build`
   - `windeployqt` runs as a post-build step and copies the Qt DLLs.
5. **shadNet folder:** next to `shadnet.exe`, put:
   - `worlds.cfg`, `scoreboards.cfg` and `clientversions.cfg` from `server/linux/shadnet/`;
   - `shadnet.cfg` from the same folder with `Host=127.0.0.1`. `Matching2Enabled=true` and
     `MatchingUdpPort=31314` are already in it.
6. **PostgreSQL** (EDB zip, version 17 or 18):
   - `initdb -D coop\pgdata -U refresh -A scram-sha-256 --pwfile=<file>`
   - `pg_ctl -D coop\pgdata -l coop\pg.log start`
   - `createdb -U refresh refresh`
   - It listens on localhost:5432 by default.
7. **Refresh** v3.7.2 `Refresh_for_Windows_x64.zip` into `coop\refresh`:
   - Start `Refresh.GameServer.exe` once so it writes its `.json` files, then stop it.
   - Set `db.json`, `bunkum.json` and `refreshGameServer.json` as in section 2.
8. **Start both servers** and check them:
   - `curl http://127.0.0.1:10061/api/v3/instance` (`server/linux/README.md:133`).
   - shadNet's log shows `STUN UDP listener on: 127.0.0.1:31314`.
9. **Accounts** (two names, for example `rigA` and `rigB`):
   - `python tools/shadnet_account.py rigA --server 127.0.0.1:31313` prints a password. Record it in
     `coop\accounts.env`, not in chat or the repo.
   - `python tools/refresh_account.py rigA --server http://127.0.0.1:10061 --password <same>`.
   - Same for `rigB`.
10. **Friends:** with no game running, use `scripts/online_accounts.ShadnetSession('127.0.0.1:31313', name, password, 'LBPPC rig')`.
    `.add(other)` as `rigA`, then as `rigB`.
11. **Build LBPPC** with the code changes below.
12. **Environment for each game**, on top of what `lbppc_iso.sh` already sets:

    ```text
    LBPPC_DATA_DIR=<coop\run-a or run-b>
    BB_SHADNET_SERVER=127.0.0.1:31313   BB_SHADNET_NPID=<rigA|rigB>   BB_SHADNET_PASSWORD=<from accounts.env>
    LBPPC_SERVER=http://127.0.0.1:10061
    LBPPC_JOIN_ALLOW=<the other name>
    BB_UPNP=0
    LBPPC_DIVERGE_KICK=0   LBPPC_POS_LOG=1   (the map's logs)
    LBP3_DISCORD=0         (lbppc.ini is copied from the user's: no Discord status from a test game, src/runtime_discord.c:136-144)
    ```

    - Leave `BB_P2P_PORT` at run.py's `0` unless clumsy needs a pinned port.
    - Relayed run only, on game B: add `LBPPC_TEST_RELAY_ONLY=1`.
13. **Direct run:**
    - A starts and reaches the Pod; B starts and joins A from the pause menu's Friends page.
    - The map's route follows.
    - **Check the run really was direct.** Neither log may have `No answer from peer ... connecting through the relay`
      (`signaling_handler.cpp:1363`) or `its packets come through the relay` (`p2p_transport.cpp:441`). A slow
      joiner can push even a loopback pair onto the relay after 4 s.
14. **Relayed run:** the same, with B on `LBPPC_TEST_RELAY_ONLY=1`. Check for:
    - B: `No answer from peer ...: connecting through the relay`;
    - A: `its packets come through the relay`;
    - shadNet: `Relay: first packet rigB -> rigA` and the reverse (`lbppc-shadnet.patch:134-138`).
    - Optionally, clumsy lag on port 31314.
15. **`down`:** collect both games' logs and `shadnet.log`.

## LBPPC code changes the rig needs

All are in `gpu/bbnet/vendor/shadps4`. These are proposals: none is written or built yet.

- **Change 1 changes nothing for two PCs.** Their peer, server and own addresses differ.
- **Change 2 changes the log lines' format everywhere.** A peer's line gains its port, and the server's STUN
  traffic gets a line of its own.
- **Changes 3 and 4 do nothing unless their switch is set.**

1. **Don't relay to the relay server or to this game's own port** (`p2p_transport.cpp:367`, section 3c).
   **Required on a 127.0.0.1 rig**: without it the relayed run can stall on lost self-wake packets. A LAN-address
   rig avoids that without it (section 3c).
2. **Key the per-peer traffic log by address and port** (`p2p_transport.h:273`, `p2p_transport.cpp:262-323`).
   **Needed to read the rig's logs.**
3. **`LBPPC_TEST_RELAY_ONLY=1`:** drop direct inbound packets (`p2p_transport.cpp:238`). **Needed for the relayed run.**
4. **`LBPPC_TEST_P2P_LOSS=<p>`:** wire the existing loss hook (`net_p2p.cpp:131`). Optional.

Name 3 and 4 in run.py's `TEST_SWITCHES` (`run.py:35-38`) so the log header shows them when set.

## Open questions

- **The Windows build itself:** untried. It has CI evidence only, and the CI uses `windows-2025` with VS 2022, not
  VS 2026. Nobody has compiled LBPPC's patch with clang-cl.
- **How often LBP3 sends its self-wake during play**, and what it holds while they're lost. A field log's
  `Online: peer 127.0.0.1` lines would show the rate. The fix above makes the question moot for the rig.
- **Can LBP3's own code tell its self-wake from a peer on the same IP?**
  - On a 127.0.0.1 rig, the game gets datagrams from `127.0.0.1:<own port>` (wake) and `127.0.0.1:<peer port>`.
  - If LBP3 matches senders by address alone, it could take one for the other. That is a rig-only confusion, and
    not one the transport can fix.
  - The game's code wasn't read for this. The Ghidra kit can check it (static first). A LAN-address rig avoids the
    question.
- **The raw ping socket's port.** Does LBP3 bind it to a fixed port (`src/runtime_extra.c:729-737`)? If it does,
  the second game's bind fails with EADDRINUSE. Its pings are already unanswered there (`:702-703`), so probably
  harmless. The first rig log's `Runtime: net bind` lines will say.
- **The save.** Which save gives the host the first story level from the Pod? The iso default is the fire-level
  save (`lbppc_iso.sh:29-30`); whether it has story progress was not checked.
- **Bunkum's version.** The per-user rate-limit reading is from Bunkum's `main`, not the version Refresh 3.7.2 pins.
- **WSL's localhost forwarding for UDP**, if WSL is ever chosen. Microsoft's page doesn't say.
- **Two games' load on one GPU and in RAM** was not estimated. A slow game slows both in lockstep, which is not a
  hold.
- **Side note for the ticket on why the relayed game is held (a reading, not verified).** The relay forwards only
  when the destination IP and port equal the target's STUN-observed endpoint (`lbppc-shadnet.patch:111-121`).
  - Suppose a game learned its peer's port from a direct packet (`signaling_handler.cpp:935-936, 950-951`), and a
    router behind which the peer sits uses a different NAT mapping per destination.
  - Then that game's relay frames name a port the server doesn't know, and the server drops them silently. Only the
    relayed side would then starve.
