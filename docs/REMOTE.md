# Outside the home: Kaleidoscope, Lēsa and your passkey

Draft design, 2026-10-18. Not built yet. Tracked in docs/STATUS.md ("Outside the home").

## What Parker decided

- **Local by default.** Aptik sets up and runs on your home network. With nothing
  else installed, nothing leaves your home.
- **Outside the home, one way only:** install Kaleidoscope, and Lēsa links your home to
  Work In Progress with your passkey. No port forwarding, no third-party tunnels, no
  other remote path.
- **Passkeys, kept by Apple.** Not passwords, not Tailscale or tmux (incredible tools,
  but not consumer products). Your passkey lives on your iPhone, in iCloud Keychain.
- **The web version becomes your home.** Signed in, the same pages as the web demo show
  your real devices, and you set them up "as if local". That's how people come to
  install Kaleidoscope / LDM OS on their Mac (or pick the iPhone or WIP Cloud as their
  always-on core).

## Build on what exists

Work In Progress already runs this pattern for Codex Remote Control, and Aptik reuses it
rather than inventing a new one:

| Piece | Today (Codex Remote Control) | For Aptik |
|---|---|---|
| Sign-in | WebAuthn passkey on wip.computer, user verification required | The same passkey and sign-in page |
| Linking the home | `codex-daemon link`: makes a P-256 key, shows a short code; you approve it on your phone with your passkey | Kaleidoscope (or `wallvol link` in the prototype) does the same for your home |
| Transport | The home dials out to a WebSocket relay on wip.computer; the browser joins with a single-use ticket | The same relay; nothing listens on your home network |
| Encryption | Browser ECDH P-256 with the home's key, HKDF-SHA-256, AES-256-GCM, sequence numbers in the AAD, plaintext refused once encrypted | The same code |
| Scope | One thread per ticket | One home, then per-device grants (below) |

The relay is a router. It sees who is connected and how much, never what's said.

## What Aptik adds

A wall panel controls heaters and speakers, so the bar is higher than for a chat:

1. **The phone pins the home's key.** At linking, your iPhone saves your home's public key
   in its Keychain. Every session checks it; a changed key means linking again, with a
   warning. The relay can't swap in another key.
2. **Your home checks your passkey itself.** At linking, the home keeps the public half of
   your passkey. Each session opens with a passkey sign-in to a challenge the home made,
   inside the encrypted channel, so the home decides who you are, not the relay.
3. **Grants per device and per action.** Lēsa grants each person (and each browser) what
   they may do: see a speaker, change its volume, see the sauna, start it. Grants are
   short-lived, renewed while you use them, and revoked from the iPhone in one tap.
4. **Heaters ask every time.** Starting the sauna (or any heater) from outside the home asks
   for Face ID on that action, and the home's own limits apply (maximum temperature,
   auto-off). A grill is never started remotely.
5. **Not a tunnel.** The home answers the panel's own API calls (list panels, set a level,
   setup), nothing else: no ports, no shell, no other service on your network.
6. **No house keys over the relay.** A remote session never gets the local API token, the
   setup QR link or a panel's unlock key. It gets only its own grants, so a stolen remote
   session can't become a local one.
7. **Off means off.** Unlinking in Kaleidoscope deletes the home's key from WIP and the grants
   from the home. Without Kaleidoscope, the home is local only again.

## In the pages

The pages already talk to the panel through one small layer: `api.js` (the local server)
or `virtual.js` (the web demo, in the browser). Remote is a third: `remote.js`, the same
calls over the encrypted relay. So the web demo at wip.computer gets a "Connect your home"
button: sign in with your passkey, pick your home, and the same panels show your real devices.

## Phases

1. The demo's "Run at home" points to Kaleidoscope (download coming), stubbed.
2. `wallvol link` in the prototype: link the Mac running the panel server, end to end over the
   existing relay, setup only (no heaters).
3. Grants, the home checking the passkey, the pinned key, heater confirmation.
4. In Kaleidoscope (the Mac app and the iPhone core), then on the panel itself.

## Open

- Setup only from outside the home, or control from anywhere too?
- Who else gets access (family), and how Lēsa offers it.
