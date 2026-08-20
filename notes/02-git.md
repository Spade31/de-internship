# Day 2: Git Mastery & Workflow Notes

## 1. Core Git Commands
- `git init`: Initializes a Git repository in the current folder.
- `git clone <url>`: Copies a remote GitHub repository to the local machine.
- `git add <file>`: Moves changes from the working directory to the staging area.
- `git commit -m "message"`: Saves staged changes to local history.
- `git commit -am "message"`: Stages and commits modified tracked files in one command.
- `git push -u origin <branch>`: Uploads local branch commits to GitHub.
- `git pull origin <branch>`: Downloads and integrates remote changes into the local branch.

## 2. Branching & Merging
- Create and switch branch: `git checkout -b <branch-name>`
- Switch branches: `git checkout <branch-name>` or `git switch <branch-name>`
- View active branches: `git branch` (local) or `git branch -a` (all)

## 3. Merge Conflicts
- Occur when two branches modify the same line in a file.
- Conflict markers:
  - `<<<<<<< HEAD`: Changes on your current branch.
  - `=======`: Boundary between changes.
  - `>>>>>>> branch-name`: Incoming changes from the merged branch.
- Resolution: Edit the file to remove markers, keep desired text, then run `git add` and `git commit`.

## 4. Ignoring Files (.gitignore)
- Used to prevent secrets and build artifacts from being tracked (e.g., `.env`, `*.log`).
- Untrack files already committed before adding to `.gitignore`:
  `git rm -r --cached .` followed by `git add .` and `git commit`.

## 5. Inspection & History
- `git status`: Displays modified, staged, and untracked files.
- `git diff`: Shows unstaged changes line-by-line.
- `git log --graph --oneline --all --decorate`: Visual ASCII graph of commit and branch history.

## 6. Standard Internship PR Workflow
- Never commit directly to `main`.
- **One branch per task:** `git checkout -b task-name`
- **One PR per task:** Push branch to GitHub, open PR against `main`.
- **PR Description format:**
  - **What:** Summary of changes made.
  - **Why:** Objective or problem solved.
- Merge exclusively via the GitHub web UI, then sync locally: `git checkout main && git pull origin main`.
