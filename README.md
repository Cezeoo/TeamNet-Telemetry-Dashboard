# TeamNet – Device Health & Telemetry Alerting Dashboard

IT26210 (DEVASC) Alternative Assessment · Group 9 · Santos, Ralleta, Hernandez

A Python tool for network engineers. It reads **live operational telemetry** from a Cisco IOS XE router over **NETCONF**, shows it on a coloured terminal dashboard, and posts **threshold alerts to a Webex Teams room** through the Webex REST API. Every commit is tested by a **Jenkins CI/CD pipeline**, which also posts the build result to Webex.

```
          NETCONF (SSH, port 830)                         HTTPS REST
 Router  ───────────────────────►  main.py  ──────────────────────────►  Webex room
(Cat8000v)   YANG XML replies     parse → check → dashboard      alerts / all-clear

 GitHub repo ──(poll every 2 min)──► Jenkins: install → flake8 → pytest → smoke run ──► Webex build result
```

## Team

| Member | Role | Owns |
|---|---|---|
| Brian Louis Ralleta | Scrum Leader · QA / CI Engineer | `tests/`, `Jenkinsfile`, `ci_notify.py` |
| Gavin Adrian Santos | Lead Python Developer (NETCONF) | `telemetry/netconf_client.py`, `parser.py`, `dashboard.py`, `main.py` |
| Andrei Hernandez | Recorder · API Integration Specialist (Webex) | `telemetry/webex.py`, `alerts.py`, `thresholds.json` |

## What it monitors

| Data | YANG model (IOS XE) | Alert rule (default) |
|---|---|---|
| Interface admin/oper status, IPv4, speed, traffic, errors | `Cisco-IOS-XE-interfaces-oper` | Enabled but DOWN → WARNING; in+out errors ≥ 100 → WARNING |
| CPU 5 s / 1 min / 5 min | `Cisco-IOS-XE-process-cpu-oper` | 5-min CPU ≥ 80 % → CRITICAL |
| Memory pools (total / used / free) | `Cisco-IOS-XE-memory-oper` | Processor pool ≥ 85 % used → CRITICAL |
| Hostname | `Cisco-IOS-XE-native` | – |

Interfaces that were shut down on purpose are ignored. The `lsmpi_io` memory pool is shown but not alerted, because on IOS XE it is always about 100 % full by design. Thresholds are in `thresholds.json`.

In `--watch` mode, Webex is only messaged when the set of problems **changes**, plus one "all clear" message when they're resolved, so the room isn't spammed. `thresholds.json` is re-read on every check, so you can change a limit while `--watch` is running and see the alert (and the all-clear) arrive live.

## Setup

1. **Python 3.10+** and the requirements:
   ```
   pip install -r requirements.txt
   ```
2. **Router access.** Log in at [developer.cisco.com/sandbox](https://developer.cisco.com/site/sandbox/), open the **Catalyst 8000 Always-On** sandbox and copy your username and password from *Access Details*.
3. **Webex bot.** At [developer.webex.com](https://developer.webex.com) → *My Webex Apps* → *Create a Bot*, copy the bot token. Create a Webex space, add the bot to it, and get the space's room ID (*List Rooms* in the API reference, or `GET https://webexapis.com/v1/rooms` with the bot token).
4. Copy `.env.example` to `.env` and fill in the four values. `.env` is in `.gitignore` and must never be committed.

## Run

```
python main.py                 # one check of the live router
python main.py --watch 30      # check every 30 s until Ctrl+C
python main.py --cpu 1         # lower the CPU limit to force an alert (demo)
python main.py --test-webex    # send a test message to the Webex room
python main.py --demo          # use the saved replies in samples/ (no router; marked DEMO DATA)
python main.py --no-webex      # don't post to Webex
```

## Tests

```
pip install -r requirements-dev.txt
pytest -v
```

29 unit tests (TC-01 to TC-27). They use the saved router replies in `samples/` and mocks for the router and Webex, so they run anywhere, need no passwords, and send no real messages.

| File | Covers |
|---|---|
| `tests/test_parser.py` | XML parsing: hostname, interfaces, up/down states, errors, CPU, memory, bad XML |
| `tests/test_alerts_webex.py` | alert rules, Webex REST calls and error codes, NETCONF client, whole app, "only message on change" |
| `tests/test_ci_notify.py` | the Jenkins → Webex build message |

## CI/CD (Jenkins)

`Jenkinsfile` defines the pipeline. Jenkins checks GitHub every 2 minutes and builds each new commit:

**Checkout → Install (venv) → Lint (flake8) → Unit tests (pytest + JUnit report) → Smoke run (`--demo`) → post result to Webex**

Jenkins setup (Windows):
1. Install Java 21 and Jenkins (LTS), finish the setup wizard with the suggested plugins.
2. *Manage Jenkins → System → Global properties → Environment variables*: add `PYTHON` = full path to `python.exe`.
3. *Manage Jenkins → Credentials*: add two **Secret text** credentials with IDs `WEBEX_TOKEN` and `WEBEX_ROOM_ID`.
4. *New Item → Pipeline* → *Pipeline script from SCM* → Git → this repo's URL, branch `*/main`, script path `Jenkinsfile`. Save and click *Build Now* once.

## Project structure

```
main.py                  command-line entry point
ci_notify.py             Jenkins → Webex build result
telemetry/
  config.py              .env + thresholds.json
  netconf_client.py      NETCONF requests (ncclient)
  parser.py              XML → Python data
  alerts.py              threshold rules
  dashboard.py           rich terminal dashboard
  webex.py               Webex REST API
samples/                 saved NETCONF replies (tests and demo mode)
tests/                   pytest unit tests
Jenkinsfile              CI/CD pipeline
thresholds.json          alert limits
.env.example             settings template (copy to .env)
```

## Limitations

- Reads telemetry by polling with NETCONF `<get>`; no model-driven streaming telemetry (gRPC/gNMI).
- One device at a time.
- Built for the DevNet lab sandbox: SSH host-key checking is off, and credentials are kept in a local `.env` file instead of a secrets vault.
- Jenkins polls GitHub instead of receiving a webhook, because it runs on a laptop without a public URL.

## Backlog

- Several devices from an inventory file
- Streaming telemetry (gNMI) instead of polling
- History of readings and a trend graph (web dashboard)
- Webex bot commands (e.g. "status" in the room returns the dashboard)
- GitHub webhook trigger for Jenkins (needs a public URL, e.g. a tunnel)

Demo recorded 17 Dec 2026.
