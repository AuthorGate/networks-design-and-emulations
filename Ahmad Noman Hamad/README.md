# SH!VA: Reproducible Network Automation and Resilience Testing

SH!VA builds a redundant OSPF network from one declarative file, injects controlled link failures, measures
the traffic outage and shows the verified state of the network in a web dashboard. It uses netlab,
containerlab, Docker and FRRouting.

| | |
|---|---|
| **Student** | Ahmad Noman Hamad |
| **Major** | Network and Information Security |
| **University** | An-Najah National University |
| **Supervisor** | Dr. Jehad Hamamreh |
| **Assigned open-source project** | [netlab](https://github.com/ipspace/netlab) |

**[Research paper (PDF)](paper/SHIVA-Final-Report.pdf)** |
**[Reproduction guide (PDF)](docs/Reproduction-Guide.pdf)** |
**[PowerPoint slides](presentation/SHIVA-Presentation.pptx)** ([PDF](presentation/SHIVA-Presentation.pdf)) |
**[Interactive presentation](presentation/SHIVA-Interactive-Presentation.html)**

![Graphical abstract](paper/Graphical-Abstract.png)

## Overview

When a link fails, users lose traffic until the routing protocol detects the failure and installs another path.
SH!VA compares two failures of the same link:

- **Physical failure:** the link loses carrier, so the router is notified immediately.
- **Silent failure:** all packets are lost while the interface stays up, so OSPF must wait for its Dead timer.

## Main features

- One file, [`topology.yml`](netlab-project/topology.yml), generates addressing, OSPF configuration and deployment.
- Scripts to start, stop, validate (18 checks), break, capture and analyse the lab.
- Repeatable failure experiments with a 20 ms probe and event-driven route monitoring.
- Web dashboard (FastAPI and React) with token authentication and live, verified network state.
- Animated presentation that works offline, and a one-click Windows launcher.
- Raw data of all 17 completed experiments, with packet captures.

## Network topology

<img src="docs/images/topology.png" alt="Network topology with primary and backup paths" width="560">

Traffic from PC1 to PC2 normally uses R2 to R3 (OSPF cost 20). If that link fails, it moves to the path through
R1 (cost 30). The Hello and Dead intervals are 1 s and 4 s.

## System architecture

![System architecture and workflow](docs/images/architecture.png)

## Experimental results

| Metric, median [range] | Physical failure (12 runs) | Silent failure (5 runs) |
|---|---|---|
| Lost probes | 1 [1-2] | 175 [164-195] |
| Traffic outage | **20.0 ms** [20.0-38.2] | **3502.8 ms** [3280.1-3899.5] |
| Route moved to the backup path * | 112.0 ms [68.8-127.4] | 3582.4 ms [3376.9-3989.1] |
| Direct route restored after repair * | 1096.9 ms [1069.4-5114.8] | 1015.2 ms [251.3-1377.2] |

\* Upper bounds that include about 57 ms of command start-up time. The outage resolution is ±20 ms.

All silent outages lie in the 3-4 s window predicted by the OSPF timers: failure detection, not route
calculation, dominates the outage. The last recorded validation passed 18/18 project checks and 5/5 netlab tests.

![Results of all 17 runs](docs/images/results-comparison.png)

Recompute all statistics from the raw data (Python 3, no packages needed):

```
python evidence/verify_evidence.py
```

## Screenshots

| Normal operation | Physical failure, traffic through R1 |
|---|---|
| ![Dashboard in normal operation](evidence/screenshots/02-live-dashboard-normal.png) | ![Physical failure](evidence/screenshots/05-physical-failure-alternate-path.png) |
| **Silent failure, OSPF not yet aware** | **Silent failure, rerouted** |
| ![Silent failure in progress](evidence/screenshots/07-silent-failure-in-progress.png) | ![Silent failure rerouted](evidence/screenshots/08-silent-failure-rerouted.png) |

## Quick start on Windows

Download or clone the repository and double-click **`START SHIVA.exe`**. It needs no installation or
administrator rights. Keep it in this folder, because it opens the files next to it.

| Button | Function |
|---|---|
| Start Project / Stop Project | start or stop the lab and dashboard on the Ubuntu VM |
| Live Dashboard | open the dashboard; the access token is copied to the clipboard for 2 minutes |
| Interactive Presentation | open the animated presentation |
| Research Paper, PowerPoint Presentation, Documentation | open the documents |
| Project Files | open this folder |

Documents and the presentation work without the VM. Windows may show a SmartScreen warning because the program
is not signed; the source is in [`launcher/src`](launcher/src/ShivaLauncher.cs) and
[`launcher/build.cmd`](launcher/build.cmd) rebuilds it.

## Offline simulation

Open [`SHIVA-Interactive-Presentation.html`](presentation/SHIVA-Interactive-Presentation.html) in a browser
(download it first; GitHub shows only its source). No internet or VM is needed. Use the arrow keys to navigate,
`F` for full screen and `?` for help. The failure experiment runs as a simulation based on the same OSPF timers
and is always labelled **OFFLINE SIMULATION**; it is not a measurement.

## Live lab

### Requirements

- Ubuntu 24.04 or newer (tested on 26.04.1), 4 GB RAM, 3 GB free disk space, internet for the first installation
- Docker Engine and containerlab 0.75 or newer (0.79.0 tested), Python 3
- For the launcher: Windows 10/11 with the OpenSSH client and SSH key access to the Ubuntu machine;
  VMware Workstation only if the VM should start automatically

The VM image and SSH keys are not part of this repository.

### Installation

```bash
git clone https://github.com/AuthorGate/networks-design-and-emulations.git shiva
cp -r "shiva/Ahmad Noman Hamad/netlab-project" ~/Ahmad-Netlab-Project
cd ~/Ahmad-Netlab-Project
sudo usermod -aG docker "$USER"      # once, then sign in again
bash scripts/prepare-checkout.sh     # once
./scripts/setup.sh                   # installs netlab 26.10 in a virtual environment
./scripts/start.sh                   # deploys the lab and waits for OSPF
./scripts/test.sh                    # expected: 18/18 PASS
```

### Failure experiments

```bash
./scripts/failover.sh --mode link      # physical failure
./scripts/failover.sh --mode silent    # silent failure
```

### Dashboard

```bash
./web-dashboard/install.sh             # once
./web-dashboard/start.sh               # prints the token and the SSH tunnel command
```

To use the launcher with your own VM, set the address, user, key path and project folder in
[`launcher/launcher.ini`](launcher/launcher.ini) and leave `HostKeyAlias` empty. More details: [reproduction steps](docs/REPRODUCTION.md),
[lab manual](netlab-project/README.md), [dashboard manual](netlab-project/web-dashboard/README.md).

## Repository structure

| Path | Content |
|---|---|
| `START SHIVA.exe` | one-click Windows launcher |
| [`netlab-project/`](netlab-project/) | topology, configurations, scripts, dashboard, raw results and packet captures |
| [`paper/`](paper/) | final paper, graphical abstract and complete LaTeX source |
| [`presentation/`](presentation/) | interactive presentation and PowerPoint slides |
| [`evidence/`](evidence/) | datasets, verification script and screenshots |
| [`docs/`](docs/) | reproduction guide and README images |
| [`launcher/`](launcher/) | launcher source, settings and build script |

Dependencies are listed in [`requirements.txt`](netlab-project/requirements.txt) (lab),
[`backend/requirements.txt`](netlab-project/web-dashboard/backend/requirements.txt) and
[`frontend/package.json`](netlab-project/web-dashboard/frontend/package.json) (dashboard).

## Engineering contribution and limitations

netlab, containerlab, Docker, FRRouting and OSPF are existing technologies. The contribution of this project is
their integration into a repeatable experiment: automation scripts, a measurement procedure with stated
precision, a dashboard that verifies the displayed path, and a complete dataset. It does not propose a new
routing algorithm.

- The network is small and runs on one virtual machine.
- The samples are small (12 and 5 runs), so no confidence intervals are reported.
- Only one OSPF timer setting was tested; BFD and fast reroute were not evaluated.
- One recovery took 5.1 s and its cause was not identified.

## Third-party software

netlab (MIT license, Ivan Pepelnjak and contributors), containerlab, FRRouting, Docker and the libraries in the
dependency files belong to their respective authors and keep their own licenses.
