# Linux Systems Troubleshooting Guide

This guide covers essential diagnostic steps and tools for troubleshooting performance and availability issues on Linux systems.

## 1. CPU Analysis

When a system is sluggish, high CPU utilization is often the culprit.

### 1.1 Quick Overview
Use `top` or `htop` to get a quick overview of the system state.

```bash
top -b -n 1 | head -n 20
```
**What to look for:**
- `%id` (idle): If this is near 0.0, the CPU is maxed out.
- `%wa` (iowait): If this is high (> 10%), processes are blocked waiting for disk I/O.
- `%st` (steal): If this is high in a cloud environment, the hypervisor is throttling you.
- Look at the process list to find the top consumers.

### 1.2 Detailed Per-Core Analysis
Use `mpstat` to see if the load is balanced across cores or if a single core is pinned.

```bash
mpstat -P ALL 1 3
```

## 2. Memory Analysis

Linux handles memory differently than other OSes, aggressively using free memory for disk caching.

### 2.1 Checking Memory Usage
```bash
free -m
```
**What to look for:**
- Focus on the `available` column, not the `free` column. The OS will free up `buff/cache` if applications need memory.
- Check the `Swap` row. If swap `used` is high and actively swapping (check `vmstat`), the system is thrashing and performance will severely degrade.

### 2.2 Finding Memory Leaks
To find processes consuming the most memory:
```bash
ps aux --sort=-%mem | head -n 10
```

### 2.3 Investigating OOM Killer
If a process mysteriously disappeared, the Out Of Memory (OOM) killer might have terminated it.
```bash
dmesg -T | grep -i oom
# or
journalctl -k | grep -i oom
```

## 3. Disk and I/O Analysis

### 3.1 Disk Space Exhaustion
A full disk can cause services to crash unexpectedly.
```bash
df -h
```
If a disk is full, find the largest files/directories:
```bash
du -sh /* 2>/dev/null | sort -rh | head -n 10
```
Sometimes a deleted file is still held open by a process, consuming space but not visible to `du`. Find these with:
```bash
lsof | grep deleted
```
You must restart the holding process to free the space.

### 3.2 Disk I/O Performance
If CPU `%wa` is high, check disk performance:
```bash
iostat -xz 1 3
```
Look at `%util` (utilization). If it's near 100%, the disk is saturated. Look at `await` (latency). High await times mean slow I/O.

## 4. Network Diagnostics

### 4.1 Checking Listening Ports
Verify that your service is actually listening on the expected port:
```bash
ss -tulpn
# or
netstat -tulpn
```

### 4.2 Traffic Capture
To see actual packets flowing (useful for debugging API issues or dropped connections):
```bash
# Capture HTTP traffic on port 80
tcpdump -i any port 80 -n -A | grep 'HTTP'
```

### 4.3 Connection Tracking
If you are running out of ephemeral ports or hitting connection limits:
```bash
ss -s
```

## 5. Process Investigation

### 5.1 System Calls
If a process is hung or behaving weirdly, see what it's actually doing by tracing its system calls:
```bash
strace -cp <PID>
# or attach and watch in real-time
strace -p <PID>
```

### 5.2 Open Files
In Linux, everything is a file (including network sockets). See what a process holds open:
```bash
lsof -p <PID>
```

## 6. Logs

Always check the system logs when something goes wrong.

```bash
# Check the system journal
journalctl -xe
# Check logs for a specific service
journalctl -u nginx.service -f
```
