# TrashCan AI | tmux reference for Omarchy Linux

**Version 1.2 · December 21, 2026** · shared by the [user manual](user-manual.md) and the [administrator manual](administrator-manual.md). Sections 1 to 3 are for everyone; section 4 is for the administrator.

Use tmux on the Mac Pro to keep a long job running when Windows disconnects. A **session** is a named workspace, a **window** is like a tab and a **pane** is one terminal within a window. Detaching leaves the workspace running. A Mac Pro reboot, shutdown or tmux server exit ends ordinary sessions.

## 1. Start, detach and reconnect

From **Windows PowerShell**, open a session for meeting notes. The command creates `notes` if missing or attaches to the existing session. The SSH option `-t` requests an interactive terminal.

```powershell
ssh -t trashcan "tmux new-session -A -s notes"
```

1. Look at the pane before typing. If a pipeline is running, leave it alone. If you see an idle Linux prompt, change to the project directory with `cd "$HOME/trashcan-ai"` and start your job.
2. To detach, press **Ctrl+Space**, release both keys, then press lowercase **d**. If Windows intercepts Ctrl+Space, try **Ctrl+B**, release, then **d**. With the direct SSH command above you return to PowerShell.
3. To check an interrupted connection, list sessions first. Attach without creating a replacement using the second command.

```powershell
ssh trashcan "tmux list-sessions"
ssh -t trashcan "tmux attach-session -t notes"
```

If the session is missing, check that you used the same Linux account and host. Inspect the previous job's output and confirm its status before rerunning. A new empty session does not recover a lost process.

## 2. Keyboard reference

**Prefix** means press Ctrl+Space or Ctrl+B and release. Then type the indicated key. Uppercase letters require Shift. Shortcuts marked **Direct** need no prefix. These bindings follow [Omarchy 4.6.1](https://github.com/omacom/omarchy/blob/v4.6.1/config/tmux/tmux.conf) and [standard tmux commands](https://man.openbsd.org/tmux.1). Local changes and the Windows terminal can affect them.

| Action | Keys |
|---|---|
| Detach safely | Prefix then `d` |
| Show Omarchy shortcuts | Prefix then `?`. Press `q` inside the help viewer to leave. |
| Choose a session | Prefix then `s`, select with arrows, press Enter |
| Browse windows and sessions | Prefix then `w`, select with arrows, press Enter |
| Rename session | Prefix then uppercase `R`, type name, press Enter |
| Previous or next session | Prefix then uppercase `P` or `N`, or direct Alt+Up and Alt+Down |
| Create a session in the current directory | Prefix then uppercase `C` |
| Create a window in the current directory | Prefix then `c` |
| Rename window | Prefix then lowercase `r`, type name, press Enter |
| Next or previous window | Prefix then lowercase `n` or `p`, or direct Alt+Right and Alt+Left |
| Move the window left or right | Direct Alt+Shift+Left or Alt+Shift+Right |
| Select window by number | Direct Alt+1 through Alt+9. Windows start at 1. |
| Split left and right | Prefix then `v`. A new pane opens to the right. |
| Split top and bottom | Prefix then `h`. A new pane opens below. Direct Alt+Enter does the same. |
| Split left and right without the prefix | Direct Alt+Shift+Enter |
| Move to another pane | Prefix then an arrow, or direct Ctrl+Alt+arrow |
| Resize a pane | Direct Ctrl+Alt+Shift+arrow in five-cell steps |
| Enlarge the current pane or restore the layout | Prefix then `z` |
| Enter scrollback | Prefix then `[`, then arrows or Page Up and Page Down |
| Copy in vi copy mode | Press `v`, move to select, then `y` to copy into tmux |
| Leave copy mode without copying | Press Escape or `q` while in copy mode |
| Paste the tmux buffer | Prefix then `]`. Check the destination first. |
| Open the tmux command prompt | Prefix then `:`, type a tmux command without the word tmux, press Enter |

**Avoid accidental termination.** Prefix then `x` kills a pane, prefix then `k` kills a window, prefix then uppercase `K` kills the whole session with every window in it, and direct Alt+Escape kills a pane if the terminal passes it through. Omarchy binds these directly. Do not count on a confirmation prompt. Prefix then `q` reloads the configuration. To leave work running, use prefix then `d`.

## 3. Practical layout for TrashCan AI

In the `notes` session, use prefix then `r` to name the window `pipeline`. Use prefix then `v` and run `trashcan-top` in the new right pane. Return to the left pane with prefix then Left. Start the pipeline there. Toggle prefix then `z` when you need the full screen. Detach and reconnect as shown in section 1.

The tmux copy buffer and Windows clipboard can be separate over SSH. If an Alt shortcut is intercepted, use the prefix alternatives or the window chooser. Avoid copying private output into a shared clipboard.

## 4. Administrator shell commands

Run these individually at a Linux shell under the session owner's account. Names are examples. A command targeting `maintenance` requires that session to exist. From inside tmux, switch clients instead of nesting another session.

| Purpose | Linux command |
|---|---|
| Check tmux version | `tmux -V` |
| List active sessions | `tmux ls` |
| Create a detached workspace, once | `tmux new-session -d -s maintenance -c "$HOME/trashcan-ai"` |
| Attach from an ordinary SSH shell | `tmux attach-session -t maintenance` |
| Observe without sending input to the running job | `tmux attach-session -r -t maintenance` |
| Switch from inside tmux | `tmux switch-client -t maintenance` |
| List windows | `tmux list-windows -t maintenance` |
| List panes across all sessions | `tmux list-panes -a` |
| Identify the current session and pane | `tmux display-message -p '#S:#I.#P'` |
| Open a separate shell for logs | `tmux new-window -t maintenance -n logs -c "$HOME/trashcan-ai"` |
| Inspect the last 60 lines of the active pane | `tmux capture-pane -p -S -60 -t maintenance` |
| Read effective prefix keys | `tmux show-options -gv prefix` and `tmux show-options -gv prefix2` |
| Inspect live bindings when the help popup fails | `tmux list-keys -T prefix` and `tmux list-keys -T root` |
| Reload a reviewed configuration | `tmux source-file "$HOME/.config/tmux/tmux.conf"` |
| End a named session after checking all jobs | `tmux kill-session -t maintenance` |

**Before ending a session**, inspect every window and pane, verify that builds, backups and benchmark writes have finished, and save needed evidence. Typing `exit` in an idle shell closes that pane. Closing the last pane can remove the window and ultimately the session. Avoid `tmux kill-server` during routine maintenance because it ends every session on that tmux server.

**Troubleshooting.** If `tmux ls` reports no server, verify the host, account and any custom socket. Running tmux under sudo can select a different server. A read-only attachment prevents ordinary typing into panes but does not hide private output. Review captured text locally and keep it out of Git. For a repeatable check, detach from a disposable session, reconnect and verify the same window names before relying on tmux for a long build.
