# Linux & Shell Cheat Sheet

## Navigation & Files
* `pwd` — Show current path.
* `cd <dir>` — Change directory (`cd ..` up, `cd ~` home).
* `ls -lah` — List all files with sizes and permissions.
* `find . -name "*.csv"` — Search files recursively.
* `cat <file>` / `less <file>` — Print all / scrollable view (`q` to exit).
* `head -n 10` / `tail -n 10` — View first / last lines (`tail -f` streams live).
* `cp -r <src> <dest>` — Copy files/folders.
* `mv <src> <dest>` — Move or rename.
* `rm -rf <file/dir>` — Remove forcefully.

## Permissions & Processes
* `chmod +x <file>` / `chmod 755 <file>` — Add execute permissions.
* `chown <user>:<group> <file>` — Change file owner/group.
* `ps aux` / `top` — List running processes / live resource monitor.
* `kill -9 <PID>` — Force kill a process.

## Disk & System
* `df -h` — Free disk space on partitions.
* `du -sh <dir>` — Disk space used by a directory.

## Text Processing & Pipes
* `|` (Pipe) — Pass output of one command as input to the next.
* `grep -i "<pattern>" <file>` — Search matching text (`-c` to count).
* `sed 's/old/new/g' <file>` — Find and replace text.
* `awk -F',' '{print $1, $3}' <file>` — Extract specific columns.
* `cut -d',' -f1,3 <file>` — Slice out delimited fields.
* `sort -n <file>` — Sort lines (numeric with `-n`).
* `sort <file> | uniq -c` — Count duplicate lines.
* `wc -l <file>` — Count total lines.

## Remote, tmux & Environment
* `ssh <user>@<host>` — Remote login.
* `scp <file> <user>@<host>:<path>` — Secure copy over SSH.
* `tmux new -s <name>` — Start session (persists when terminal closes).
* `Ctrl+B` then `D` — Detach from tmux (`tmux attach -t <name>` to resume).
* `export VAR="val"` — Set temporary environment variable.
* `source ~/.bashrc` — Reload shell configuration and persistent exports.