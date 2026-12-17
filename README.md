<img src="assets/icons/AppIcon-1024.png" width="96" alt="RTX Spark icon">

# RTX Spark

English · [中文](README.zh-CN.md)

RTX Spark lets you use a Mac or phone to check the status of a Windows RTX workstation without a monitor, send it tasks, and view its desktop.

![RTX Spark in English](assets/screenshots/rtx-spark-v2-en.png)

## What you can do

### Check status

- See whether the workstation is online and which actions the current connection supports.
- Check GPU power, temperature, utilization, and memory use.
- Review recent power readings and peaks.
- Measure time to first token on demand and see why a probe failed.

### Send tasks

- Preview the plan, execution channel, and restrictions before submitting a task.
- Search authorized folders, refine a search, or cancel a task.
- Preview or download results. Folder aliases respect the same access limits.
- Run commands when enabled and inspect their output and exit codes.
- Start a combined CPU and GPU stress test on Windows and check whether load increased.

### View the desktop

- Check the user session, lock state, DPI, and available display area.
- Capture the desktop in a Windows user session.
- Click using the latest frame. Capture a new frame if it expires or the display layout changes.

## What you cannot do and why

- A direct SSH command session has no interactive user desktop for screenshots or clicks. Combined stress tests also require the local Windows daemon. An SSH tunnel can forward requests to a daemon already running in the signed-in user's session.
- A locked session or missing display surface prevents desktop capture. Diagnostics cannot create a virtual display.
- A standard user process cannot click an elevated window. Clicks are also blocked if permissions cannot be verified.
- A read-only monitoring key cannot run tasks. Demo mode simulates commands.

## Experimental features

Three-tier model orchestration, cloud routing, live frames, text entry, and tool launching are hidden by default. Enable experimental features in Settings to see these options. The daemon still blocks text entry. The switch does not grant system privileges.

## Quick start

Use Python 3.9 or later. Run commands from the repository root.

**Try the demo on a Mac**

```sh
python3 daemon/spark_daemon.py --demo
```

Open `http://127.0.0.1:7860`. Press Ctrl+C to stop the demo.

**Install on Windows**

Sign in as the user whose desktop you want to view. Run this in PowerShell.

```powershell
.\scripts\install_windows_rtx.ps1 -RegisterStartup
```

The default listener is `127.0.0.1:7860`. The logon task runs with standard privileges. Read the full token privately on Windows from `%USERPROFILE%\.rtx-spark\token.txt`.

**Connect from a Mac through SSH**

Enable SSH and port forwarding on Windows first. Replace the account and host below. Leave the terminal open.

```sh
ssh -N -L 127.0.0.1:17860:127.0.0.1:7860 user@windows-host
```

Connect the Mac app or browser to `http://127.0.0.1:17860` and enter the full token. To build the Mac app, run `bash scripts/build_macos_app.sh` in another terminal and open `dist/RTX Spark.app`.

**Connect a phone on your LAN**

On a trusted network, run `.\scripts\install_windows_rtx.ps1 -RegisterStartup -Lan` on Windows. Connect the phone to the same network, open the workstation URL printed by the installer, and enter the full token. If the firewall rule fails, ask an administrator to configure it. For deployment from a Mac, use `bash scripts/deploy_to_rtx.sh --lan user@windows-host`. Omit `--lan` for loopback only.

## Security

- The Windows installer enables `--allow-exec` by default. Anyone with the token can run arbitrary PowerShell commands with the daemon account's privileges and click the desktop where permitted. Use `-NoExec` for monitoring. Running Python directly leaves command execution off by default.
- The service control API is off by default. Use `-SystemControl` to enable it. Service changes require administrator privileges. Older commands can still use `-NoSystemControl`. Disabling this API does not restrict arbitrary shell commands.
- Non-loopback listeners require a token. With `-Lan`, the daemon binds to `0.0.0.0` and the installer attempts to allow the local subnet through the firewall. HTTP is unencrypted. Keep the port off the public internet.
- Deployment JSON shows only the first four token characters. Older Swift clients need the full value entered manually. The compatibility option `-EmitToken` prints the secret. See docs/README.md.
- Keep the read-only monitoring key (`--ssh-key`) separate from the execution key (`--ssh-exec-key`). Never grant execution rights to the monitoring key.

## Verification status

| Area | Automated on Mac | Requires a Windows workstation |
| --- | --- | --- |
| Status, tasks, authentication, folder access | Loopback HTTP and temporary folders | Account permissions, installer, firewall |
| GPU, Ollama, stress tests | Simulated load, timeouts, thermal cutoff | Drivers, models, actual load |
| SSH | Fake process, argument handling, responses, tunnel lifecycle | Keys, network, forwarding |
| Desktop | Simulated sessions, capture, coordinates, click permissions | Displays, lock state, permissions, click accuracy |

Run `python daemon/spark_daemon.py --doctor` on Windows. It checks the supplied configuration without starting HTTP. ✓ means pass, ✗ means fail, and ○ means skipped or unknown. Exit code 0 means no failed checks. Code 3 means some checks failed. Add `--demo` for offline diagnostics.

## API

Prefix every path below with `/v1`. When a token is set, send `Authorization: Bearer <token>`. The static page, icon, and manifest are public.

| GET | POST |
| --- | --- |
| `/health`, `/summary`, `/events` (SSE) | — |
| `/plan?prompt=…` | `/plan` |
| `/tasks`, `/tasks/{id}/results` | `/tasks`, `/tasks/{id}/refine`, `/tasks/{id}/cancel` |
| `/access/requests` | `/access/request`, `/access/{id}/decide`, `/access/policy` |
| `/virtual-desktop`, `/virtual-desktop/frame`, `/screenshots/{filename}` | `/virtual-desktop/prepare`, `/virtual-desktop/screenshot`, `/virtual-desktop/input` |
| `/inference`, `/inventory` | `/inference/probe`, `/inference/select-model`, `/inference/config` |
| `/models/self-check`, `/models/pull` | `/models/self-check`, `/models/pull`, `/models/pull/cancel` |
| `/models/architecture` | `/models/architecture/apply`, `/models/architecture/test`, `/models/role` |
| `/tools` | `/tools/launch`, `/tools/stop` |
| `/memory` | `/memory/alias`, `/memory/clear` |
| `/media/preview?path=…`, `/media/download?path=…` | — |

Changelog: [CHANGELOG.md](CHANGELOG.md)

License: [MIT](LICENSE)
