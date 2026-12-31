# wsandbox (experimental)

Run one program with fewer rights. Off unless you invoke it.

    wsandbox [--ro PATH]... [--rw PATH]... [--allow-net] [--max-procs N] [--] PROGRAM [ARG]...
    wsandbox --rw /tmp/work sh

## What is enforced
| Restriction | Mechanism |
|---|---|
| Read and execute only `/bin /sbin /usr /lib /lib64 /etc`; read `/dev/null`, `/dev/zero`, `/dev/urandom` (write `/dev/null`) | Landlock |
| `--ro` paths readable and executable; `--rw` paths readable and writable, not executable; all else denied (including your home and `/tmp`) | Landlock |
| No new sockets unless `--allow-net` (all families) | seccomp |
| No `ptrace`, no `io_uring`; foreign syscall tables kill the process | seccomp |
| Inherited file descriptors above 2 are closed; no core dumps; `no_new_privs` | process setup |
| Process limit (default 128, `--max-procs`) | rlimit; it counts **all** of the user's processes |

It fails closed (exit 125, program not run) if Landlock ABI 3 or any step is unavailable, and it refuses to run as root.

## What it does NOT do
- It is not a container: no PID, mount or network namespace. The program **can signal (kill) other processes of the same user**.
- Landlock in Linux 6.6 does not control metadata: the program can `chmod` or touch files the user owns, and can probe whether a path exists.
- stdin, stdout and stderr stay open: whatever they point to is reachable.
- No memory or CPU quotas (needs cgroups, not enabled).
- `/proc` and `/sys` are not granted, so tools like `ps` fail inside unless you pass `--ro /proc`.
- It has had no independent security review. Do not use it as the only barrier against hostile code.

## Verification
`tests/host/test_wsandbox.sh` (host kernel: each blocked action is paired with a working control) and the `sandbox-*` lines of the in-guest `selftest` (CI, QEMU).

## Next steps
Deny `kill` outside the sandbox (PID namespace or a newer kernel's Landlock signal scoping), memory limits after cgroups, a config file of profiles only once there is a real user of it.
