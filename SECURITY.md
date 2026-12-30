# Security

## Retired Matter keys in the git history

This applies to the private working repo (not this public repo). The
public repo `wip-aptik-model-01` starts from a fresh copy without that history,
so it never contained these files.

In the private repo, commits `a9629c8` through `7ad97a3` (2026-10-13) contain a folder
`matter/wallvol/` with a Matter controller identity: a root key pair,
certificates, and a commissioning passcode. The prototype's Matter bridge
(matter.js) generated it locally the first time it ran, and it was committed
by mistake.

That identity is retired and controls nothing:

- It was deleted and replaced with a new one in `f73f2c3`, before any device
  was paired with it. No plug, light or other device has ever trusted it.
- It was never used with any real device, account or network.
- The `matter/` folder is now ignored by git, so the bridge's current identity
  is never committed.

If a secret scanner flags these files, the alert can be closed as revoked.

## The demo server's API

The prototype server (`wallvol`) controls real devices: speakers, a sauna,
plugs. A review on 2026-10-13 found its API was open: any website open in your
browser could send it commands (for example, start the sauna or erase every
setting), DNS rebinding could read its replies, and with `--lan` anyone on the
network could use it. The Matter bridge on 127.0.0.1:5541 had the same gap.
Fixed on branch `security-hardening`:

- **Host allowlist:** requests must be addressed to 127.0.0.1, localhost, ::1
  or, with `--lan`, this computer's network address (blocks DNS rebinding).
- **JSON and origin:** every change must be `application/json` (a website
  can't send that without the browser asking first) and, if the browser sends
  an Origin, it must be this server's.
- **Per-launch token:** every `/api` call needs `X-Wallvol-Token`. Pages get
  it only when loaded from this computer, or by the phone that opened the
  setup QR code (the code carries it). Scripts read it from
  `credentials/api-token`.
- **Matter bridge:** answers only its own host name and requests carrying a
  secret the server makes at each launch.
- **Device text is text:** error messages from devices (e.g. a Sonos HTTP 500
  body) are cleaned on the server and shown as text on the panel, never as
  HTML.
- **Names are short plain text:** panel names, device names and locations
  (rename, the Names screen, setup's Panel / Location / Device Name) are cut to 24 characters
  with control characters removed, and the pages show them as text.
- **The web demo at /web/:** never gets the token, so it can't use the API.
  It keeps its browser storage under its own keys, apart from the real
  panel's settings and the iPhone's unlock key.

Tests: `tests/test_security.py`, and the "Security" checks in
`tests/e2e_test.py`.

## Plan: securing the links between devices (2026-10-15)

Parker: when you add devices and they talk to each other, it must be
completely secure. Where each link stands, and the plan. Reviewed by
airplay-review (2026-10-15); its findings are folded in below.

### Today

"Plain files" below means owner-only files (0600) on the computer running
the server: `config.json` and `credentials/`.

| Link | Today (prototype) | Gap | Plan |
|---|---|---|---|
| Panel ↔ panel (sync) | All panels run inside one server process; "sync" is shared memory | No real protocol yet | Panels join a home with a certificate; sync over authenticated, encrypted sessions (below) |
| Phone ↔ panel | The QR link carries the API token; iPhone unlock is HMAC-SHA256 signed (60 s window, single-use nonce) | With `--lan` it's plain HTTP, so the token can be read on the Wi-Fi (see "`--lan` is plain HTTP" below). Since 2026-10-18 the server enforces the lock: a locked panel answers 423 to everything but unlocking (code, signed phone unlock), its screen and relocking. Still open: a token holder can unlock with `POST /api/panels/{id}/lock {"locked": false}` (no code, no HMAC), and setup's finish / matter / account routes hand out the panel's unlock key without checking the lock. Unlock nonces and code-lockout counters live in memory (a restart re-allows a captured unlock within 60 s) | A locked panel unlocks only with its knob code, a signed phone unlock, or an admin certificate. The unlock key is issued only during setup, over the authenticated channel. Lockout counters kept across restarts, with growing delays |
| The QR setup link | The full API token, valid until restart, in a URL. Now taken out of the address bar and the tab's back / forward entry after load (kept for that tab only; the browser's global history still recorded it), and pages send no referrer | Still visible on the panel's screen and in a screenshot of it | A one-time, expiring setup code, used up by the joining handshake (below) |
| Wi-Fi provisioning | Simulated | | ESP-IDF provisioning with security 2 (SRP6a) using the setup code |
| Phone ↔ panel over BLE (unlock key handover) | Not built | | Never "Just Works" pairing; tied to the setup code |
| Panel ↔ HomePod | HAP pair-setup once with the AirPlay password (as the SRP PIN); long-term keys; encrypted | Keys and the home's AirPlay password in plain files | Each panel its own HAP pairing; keys in protected storage; the AirPlay password kept on the phone (Keychain), not on panels |
| Panel ↔ Matter devices | Matter CASE sessions, certificates | Fabric credentials in plain files | Each panel its own node certificate; removed from the device's ACL when the panel is removed |
| Server ↔ Matter bridge | Loopback only, plus a per-launch secret in the environment | Fine for the prototype | Gone on the chip (Matter runs in the firmware) |
| Panel ↔ Sonos | HTTP on the LAN | No authentication: anything on the network can change their volume (the vendor's design) | Can't fix from our side; the plugin card says so |
| Panel ↔ Syng | `wss://` with certificate checks off (`syng.py`); the firmware verifies against Syng's CA (`main/drivers/syng-ca.pem`) and refuses to connect without it | Encrypted, but anyone can pretend to be the Cell | Pin the Cell's certificate at first contact and warn if it changes |
| mDNS discovery | Trusts what answers | A fake "Den" on the network: HAP protects HomePods after pairing; Sonos has no protection | Pin identities after setup; show changes |
| Panel ↔ HUUM / Traeger | HTTPS to their clouds (certificates checked) with the user's login | Logins in plain files | Protected storage; per-panel tokens where the API allows; revoked on removal |
| Firmware updates and plugin installs | Simulated (Auto Update) | | Signed releases, anti-rollback (secure-version eFuse), signing key offline or in an HSM, not a CI secret |
| Panel ↔ the AI loop and voice | Not built | Untrusted input (speech, vendor docs) can carry prompt injection | Generating or installing a plugin needs the owner's phone (docs/SELF_IMPROVING.md) |
| Plugins | Python drivers in the server | No sandbox | WebAssembly sandbox with manifest-limited access (docs/SELF_IMPROVING.md) |

### Joining a home

A key made at first boot proves nothing by itself, so the first contact has
to be authenticated, or anyone on the Wi-Fi or BLE during setup could stand in
the middle:

- The panel's QR code carries a **one-time setup code and a fingerprint of the
  panel's public key**. The phone and the panel run a **PAKE** (SPAKE2+, as in
  Matter's PASE and HomeKit's setup code) with it, then check the key.
- Optionally an **attestation certificate** signed by WIP at manufacture (like
  a Matter DAC) proves it's a real Aptik.
- Only then does the phone issue the panel a certificate for the home.

**Recommendation (airplay-review): make the panels Matter devices** rather than
building our own group. Matter brings PASE for joining, CASE sessions,
multiple admins, ACLs, attestation and removal from the fabric; esp-matter
supports the ESP32-S3. Panel ↔ panel sync becomes a custom cluster over CASE.
A home-made certificate group plus Noise is more to get wrong.

### Once joined

- **Every link authenticated both ways and encrypted** (CASE, or TLS 1.3 with
  the home's certificates).
- **Signed sync with versions.** Each change carries the signing panel's
  certificate and a per-panel counter; the others check both, so an old
  change can't be replayed and a removed panel's changes are refused. The
  member list itself is signed by the phone and versioned.
- **Sync never copies secrets between panels.** Each panel holds its own
  credentials per device where the protocol allows (its own HAP pairing, its
  own Matter node certificate, its own cloud token).
- **Removing a panel** revokes its home certificate and its own per-device
  credentials (HAP pairing removed, Matter ACL entry removed, cloud token
  revoked), and tells you what to change where that isn't possible (the
  AirPlay password, a cloud password).
- **More than one admin.** The home's root can't leave the phone's Secure
  Enclave, so a lost phone would mean nobody can add or remove panels: a second
  phone gets an admin certificate, plus a recovery key kept offline.

### On the chip (ESP32-S3)

- **Where keys live.** The S3's Digital Signature peripheral is RSA only, with
  no ECDSA key peripheral, so P-256 keys (Matter, ECDSA TLS) would sit in
  encrypted flash or NVS, where any code on the chip can read them; the
  plugin sandbox becomes that key's boundary. Options: an RSA device key in
  the DS peripheral, an external secure element (ATECC608B or SE050), or a
  later Espressif chip with an ECDSA peripheral. To decide with the board.
- **Release checklist:** flash encryption in Release mode, Secure Boot V2, JTAG
  off, UART download in secure mode, HMAC-based NVS encryption, anti-rollback,
  the release signing key offline or in an HSM.
- **Assume a panel can be opened.** Glitch attacks on ESP32 secure boot are
  published, so design for "one extracted panel exposes only its own
  credentials" (the per-panel credentials above).
- **Heater limits in the firmware**, never in plugins: maximum temperature,
  auto-off, a grill never started.

### Open decision: firmware that isn't Verified

The plan's "Yours" path (docs/SELF_IMPROVING.md) runs any firmware you choose.
Unsigned firmware booting with access to the key store could read the home's
keys and every device secret, and "Factory reset returns to Verified" needs a
recovery image that user firmware can't overwrite. Two ways:

1. **Owner-enrolled signing keys.** Secure Boot V2 on the S3 holds up to three
   key digests and can revoke them: the owner adds their own key.
2. **Wipe on the way out.** Firmware that isn't Verified boots with the keys
   wiped and a fresh identity, and rejoins the home as "Yours", labelled as
   such to the other panels.

Not started; tracked in docs/STATUS.md.

## The lock protects one panel; the token is the home's key

The lock is a child lock on the wall: a locked panel refuses changes to its own
controls (server-enforced, 423). It doesn't protect the home. Anyone with the
API token can still add a new, unlocked panel, set up any device in the home on
it (the sauna included) and drive it, rename devices or change units. The token
is the real boundary, so treat the setup QR code like a house key: it carries
the token when it points at your network address (`--lan`).

## `--lan` is plain HTTP (open)

`--lan` serves the panels and setup to your phone over plain HTTP, so anyone on
the same Wi-Fi who captures the traffic can read the API token, and whatever is
typed in setup: the AirPlay password and the HUUM and Traeger logins. Without
`--lan` everything stays on 127.0.0.1 and nothing crosses the network.

Until the server has TLS: use `--lan` only on a network you trust, only for
setup, and stop it after. The server says so when it starts. The real panel
won't have this gap: setup goes over Bluetooth with a setup-code PAKE, and
outside the home only through Kaleidoscope with a passkey.

Being decided (airplay-review's item 5): refuse cloud logins and the AirPlay
password over `--lan` until there's TLS, which would also stop setting up a
password-protected HomePod from a real phone.

## Clickjacking and framing

Every response carries `Content-Security-Policy: frame-ancestors 'self'` and
`X-Frame-Options: SAMEORIGIN`, so no other site can show the pages in a frame
and trick a click (tested in `tests/test_security.py`).

## Firmware logs

The firmware never logs a login (the HUUM email and password have their own
setting and field, not the host). A newly generated unlock key is logged only
in a development build (`WVP_DEV_LOG_UNLOCK_KEY`, off by default). The build
never sets `CONFIG_ESP_TLS_INSECURE` or `CONFIG_ESP_TLS_SKIP_SERVER_CERT_VERIFY`.

## Your own setup

Settings the panel creates on your machine (HomePod pairing keys, Matter
identity, HUUM and Traeger sign-ins) live in `~/.wallvol/`, or in ignored
files and folders in the repo when you use `run.sh`. Never commit them.

