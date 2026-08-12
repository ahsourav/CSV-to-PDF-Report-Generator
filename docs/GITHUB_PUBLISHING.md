# GitHub Publishing Guide

## Pre-publish checklist

Before pushing the repository:

- Confirm `Data/` contains demonstration/sanitized data only.
- Confirm no passwords, database credentials, API keys, customer names, or confidential plant information are present.
- Compress the demonstration video and place `DemonstrationVideo.mp4` directly in the repository root.
- Build the optional Windows executable with the separately supplied developer tools.
- Check the executable size before committing it. GitHub normal Git pushes reject individual files above 100 MiB.
- Keep the EXE builder and video-compression utilities outside this repository.

## Create the repository

From the project folder:

```bash
git init
git add .
git commit -m "Initial release - Autoclave Report Generator"
git branch -M main
git remote add origin <YOUR_GITHUB_REPOSITORY_URL>
git push -u origin main
```

## Recommended customer sharing

For customer review, a **private repository** is usually preferable until publication rights and confidentiality are confirmed. Invite the customer as a collaborator or share access through your organization's normal GitHub process.

## Large executable note

Place the portable `AutoclaveReportGenerator.exe` directly in the repository root. If it exceeds GitHub's normal per-file Git limit, use a GitHub Release asset or Git LFS instead of forcing it into normal Git history.
