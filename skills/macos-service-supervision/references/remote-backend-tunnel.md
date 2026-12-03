# Reaching an off-LAN backend from a local service

Use when a local service (dashboard, proxy, monitor) is healthy on the Mac but every
remote data source it polls reports "host unreachable" because those hosts live on a
home LAN that the Mac can only reach through one machine that *is* on the tailnet/VPN.

## Shape

- The service keeps talking to `127.0.0.1` — never to a LAN IP it cannot route to.
- Each unreachable backend gets one long-lived SSH tunnel, forwarded through the
  reachable hop, and the service's config points at `127.0.0.1:<tunnel-port>`.
- The watchdog owns the tunnel as well as the process: a tunnel that dies silently
  turns the service into a wall of "unreachable" cards.

## Tunnel

```bash
nohup ssh -N \
  -o ExitOnForwardFailure=yes \
  -o BatchMode=yes \
  -o ServerAliveInterval=15 \
  -o ServerAliveCountMax=3 \
  -L 127.0.0.1:<tunnel-port>:<lan-ip>:<svc-port> \
  <tailnet-alias> >> ~/Library/Logs/<svc>-tunnel.log 2>&1 &
```

Why each flag:

- `ExitOnForwardFailure=yes` — a failed bind exits instead of hanging as a live process
  that forwards nothing.
- `BatchMode=yes` — fail loudly on a missing key rather than blocking on a password
  prompt that nothing will ever answer under `nohup`.
- `ServerAliveInterval` / `ServerAliveCountMax` — a dead link drops the process so the
  watchdog's port probe can see it; without them a half-open session keeps the local
  port bound and the probe reads healthy while nothing flows.
- `ConnectTimeout=15` — a connect attempt against an unreachable hop fails in seconds
  instead of hanging until the watchdog's own tick expires, so one flap costs one tick.
- `TCPKeepAlive=yes` — keeps the NAT mapping warm on a home router that would otherwise
  expire the idle forward after minutes and turn a working tunnel into a dead one.

## When the hop itself is unreliable

Establish HOW the two machines are connected before blaming the tunnel flags:

```bash
tailscale status       # "direct 192.168.1.x:41641" vs 'relay "dfw"'
tailscale netcheck     # PortMapping empty => router has no NAT-PMP/UPnP
tailscale ping <host>  # shows the path actually in use for that peer
```

A `relay` path means every byte transits a DERP server. SSH over a flaky relay dies
mid-session with `connect to host <ip> port 22: Operation timed out`, so the tunnel
flaps every few minutes and the dashboard reports the backend unreachable while the
service config is perfectly correct. Re-pointing the service at another address does
nothing; the defect is the network path.

What to do about it:

- Keep each failure SHORT (`ServerAliveInterval=10`, `ServerAliveCountMax=6`,
  `ConnectTimeout=15`) so the watchdog restores the forward on its next tick instead of
  leaving a half-open port bound.
- A watchdog that keeps restarting the same tunnel must not narrate every restart into
  the user's chat: set the job's delivery to `local` and keep the one-line restart
  message in the log, otherwise the repair becomes a notification stream.
- The durable fix needs the user's router — UPnP/NAT-PMP enabled, or the tailnet's UDP
  port (41641 by default) forwarded to the backend host, then `tailscale status` shows
  `direct` instead of `relay`. State plainly that the tunnel is the interim and the flap
  continues until the path stops being a relay; never report the hardened tunnel as
  "fixed".

## Watchdog ordering

1. Probe the tunnel port (`nc -z 127.0.0.1 <tunnel-port>`); if closed, start the tunnel,
   `sleep 3`, re-probe, and report success/failure as its own line.
2. Then probe the service's health endpoint and restart it detached if needed.
3. Healthy path stays silent (`exit 0`, empty stdout) — under `no_agent` cron every byte
   is delivered to the user.

## Wiring the service

Config keys differ per project; the general rule is that **every** host it uses to reach
that backend must move together — the SSH host (for remote command probes) *and* the
HTTP/metrics host. Changing only one leaves the card half-populated: metrics flow but the
node still shows unreachable, or vice versa.

## End-to-end check after the change

- The backend's own metrics endpoint returns its `online`/`ok` field as true.
- The rendered page shows every node, not just the API count.
- Kill the tunnel, run the watchdog once, and prove the port reopens and metrics resume.

## What to hand the user when the clean fix needs admin rights

Joining the unreachable node to the tailnet, or advertising its LAN subnet from the
reachable hop, is the durable fix — but both need rights the agent does not have
(sudo on the node, route approval in the admin console). Do not attempt them silently
and do not report the tunnel as equivalent: state the tunnel as the working interim, and
give the user the two commands that would replace it.
