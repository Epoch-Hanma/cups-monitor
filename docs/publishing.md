# Publishing and maintaining releases

This project can be pushed to a new GitHub repository, including its history
and release tag. Review the MIT license and public sample configuration before
publishing. Never commit your actual local configuration.

If using the repository ZIP, extract it, enter its root and verify that the
Git metadata is present:

```bash
git status
git log --oneline
git tag
```

Set your own Git author identity for future commits if not already configured.

## GitHub CLI

With GitHub CLI installed and signed in, create a public repository in your
account. To preview privately first, replace `--public` with `--private`.

```bash
gh auth login
gh repo create cups-monitor --public --source=. --remote=origin --push
git push origin v0.2.0
```

## Git and the web interface

Create a new empty GitHub repository named cups-monitor (do not initialize
a README, license or .gitignore). Replace YOUR_USERNAME below:

```bash
git remote add origin https://github.com/YOUR_USERNAME/cups-monitor.git
git push -u origin main
git push origin v0.2.0
```

GitHub will render README.md and recognize the license. Check the Actions
tab for the offline tests. Remote CI is not verified until it runs on GitHub.
Create a release from the v0.2.0 tag through the Releases page if desired.
GitHub provides source archives automatically.
