# Setup from scratch

Versions used: Ubuntu 24.04 (under WSL2 on Windows 11), g++ 13.3, CMake 3.28, **ns-3.48**, **5G-LENA (`nr`) v5.1**. Other ns-3 or 5G-LENA versions may not compile or may give different numbers.

## 1. Linux

On Windows, open PowerShell and install WSL2 with Ubuntu, then restart if asked:

```powershell
wsl --install -d Ubuntu-24.04
```

Run everything below in the Ubuntu terminal and keep the files in the Linux home folder (`~`), not under `/mnt/c`, where builds are much slower. On native Ubuntu 24.04 skip this step.

## 2. Packages

```bash
sudo apt update
sudo apt install -y git g++ cmake ninja-build pkg-config python3 python3-pandas python3-matplotlib \
    libc6-dev sqlite3 libsqlite3-dev libeigen3-dev
```


## 3. Sources

```bash
cd ~
git clone https://github.com/batuhanxerl/datacom.git
git clone --branch ns-3.48 https://gitlab.com/nsnam/ns-3-dev.git
cd ns-3-dev
git clone --branch v5.1 https://gitlab.com/cttc-lena/nr.git contrib/nr
```

Git prints a "detached HEAD" note for the two tags; that is expected.

## 4. Add this project and build

From `~/ns-3-dev`:

```bash
cp -r ~/datacom/scratch/embb-urllc-kpi scratch/
git -C contrib/nr apply ~/datacom/patches/nr-v5.1-qos-zero-weight.patch
./ns3 configure
./ns3 build embb-urllc-kpi
```

The first build took about 16 minutes with 5 parallel jobs on a laptop. Keep the default build profile. It leaves runtime asserts on, and it is the one all results were made with. If the machine runs out of memory while compiling, limit the parallel jobs: `./ns3 build embb-urllc-kpi -j 2`.

## 5. Check that it works

```bash
bash scratch/embb-urllc-kpi/check_install.sh
```

This takes about 2 minutes. It runs scenario B at 25.6 Mbit/s of URLLC with seed 1, once per scheduler, and compares the output with our stored results. It also checks that the adaptive scheduler with both triggers off gives exactly the PF output.

## 6. Run the experiments

All scripts are started from `~/ns-3-dev`. They skip runs whose output file already exists, so an interrupted sweep can be restarted with the same command. Most take `JOBS=<n>` for the number of parallel simulations; `run_sweep_v2.sh`, `run_threshold_sweep.sh`, `run_sweep_v4.sh` and `run_heldout.sh` have a `JOBS=6` line to edit instead.

The order for the main results and the script for each side experiment are in the [README](../README.md#running-it).

## Problems

| Symptom | Cause |
|---|---|
| Wrong or unreadable decimal numbers | a system locale with decimal commas; put `LC_ALL=C` before the command |
| QoS run stops with "Weight must be greater than zero" | the patch in step 4 was not applied, or the build is older than the patch |
| A script says `ls: cannot access 'build/scratch/...'` | not started from the ns-3 root, or not built yet |
| Edits to the scheduler have no effect | the copy in `~/ns-3-dev/scratch` is the one that is compiled; edit it there and rebuild |
