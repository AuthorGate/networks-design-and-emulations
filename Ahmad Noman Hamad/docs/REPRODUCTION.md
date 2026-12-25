# SH!VA Network Automation Lab: Reproduction Guide

Ahmad Noman Hamad, Network and Information Security, An-Najah National University.
Supervisor: Dr. Jehad Hamamreh.

The full illustrated version is `Reproduction-Guide.pdf` in this folder. This file is the short checklist.

## 1. What you need
- Ubuntu 24.04+ (the original runs in a VMware Workstation VM), 4 GB RAM, about 3 GB free disk, internet the first time.
- Docker (user in the `docker` group). netlab, Containerlab, Ansible and FRRouting are installed by `setup.sh` (netlab 26.10, FRR 10.7.1 container image).
- Windows (optional): the START SHIVA launcher, OpenSSH client (built into Windows 10/11), and VMware Workstation if you want the VM started automatically.

## 2. Copy the project to Linux
`netlab-project/` is one complete tree: topology, scripts, dashboard, recorded results and captures.

```bash
git clone https://github.com/AuthorGate/networks-design-and-emulations.git shiva
cp -r "shiva/Ahmad Noman Hamad/netlab-project" ~/Ahmad-Netlab-Project
cd ~/Ahmad-Netlab-Project
bash scripts/prepare-checkout.sh    # once: executable bits and the four "latest" links
```

## 3. Build and run the lab
```bash
sudo usermod -aG docker "$USER" && newgrp docker   # one time only
cd ~/Ahmad-Netlab-Project
./scripts/setup.sh        # venv, netlab, ansible, netlab create (no sudo)
./scripts/start.sh        # lab up, configs, OSPF wait
./scripts/status.sh       # expect RUNNING (5/5), OSPF Full, PC1<->PC2 reachable
./scripts/test.sh         # expect 18/18 PASS
```

## 4. Repeat the experiment
```bash
./scripts/failover.sh --mode link            # physical failure (ip link set eth2 down on R2)
./scripts/failover.sh --mode silent          # silent failure (tc netem 100% loss, link stays UP)
./scripts/failover.sh --mode link --capture  # with OSPF packet captures
```
Each run writes `results/failover/<timestamp>-<mode>/` (probe.csv at 20 ms, summary.json, monitors, traceroutes).
Expected behaviour: about 1 lost probe (around 20 ms) for physical failures, and 3 to 4 s for silent failures (Dead 4 s minus up to one Hello interval of 1 s).

Recorded results (12 physical + 5 silent runs): physical outage median 20.0 ms [20.0-38.2], silent outage median 3502.8 ms [3280.1-3899.5].
Check them with `python evidence/verify_evidence.py`.

## 5. Web dashboard
```bash
./web-dashboard/install.sh   # first time
./web-dashboard/start.sh     # prints the token and the tunnel command
```
Windows: `ssh -N -L 8088:127.0.0.1:8088 <user>@<VM-IP>`, then open http://127.0.0.1:8088. Or use START SHIVA.

## 6. Paper
`paper/LaTeX-Source`: pdflatex, bibtex, pdflatex, pdflatex on `SHIVA_MainArticleLatexFile.tex`.

## 7. START SHIVA on another computer
Edit `launcher/launcher.ini`: `SshUser`, `SshHosts` (VM IP), `SshKey` (your private key path, never copied into the package), `ProjectDir`, `VmxPath` (or `UseVmware=no`).
Rebuild if needed with `launcher/build.cmd` (uses the .NET Framework 4 compiler included with Windows).
