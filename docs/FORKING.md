# Making your own fork

This firmware is shared as-is. The easiest way to change it is to fork it on GitHub and run your own builds.

## 1. Fork and point updates at your fork

- Fork the repo on GitHub. Actions must be enabled on your fork for the build to run.
- Change `REPO=` in `scripts/check-bbctrl-update` to `<you>/<your-repo>`.
- Change the repo named in `src/pug/templates/admin-general-view.pug` ("updated from github.com/...").
- Optionally rename the package: it's `onefinity-todd-<version>.tar.bz2`, set in `tools/build-package.sh`.

Until you do this, a controller running your build will offer the original repo's releases under Check for
updates.

## 2. Pick a version

Bump `version` in `package.json` and `self.version` in `src/py/bbctrl/Config.py` (they must match). Use a version
higher than the one installed on your controller.

## 3. Build and release

Push to `main`. GitHub Actions builds and makes a pre-release. Download the `.tar.bz2` from it and install it with
Admin > Upgrade via File. When you're happy, edit the release and set Release label to None, so it becomes
Latest and Check for updates will find it.

Or build locally with Node 16: `tools/build-package.sh`.

## 4. Using an AI assistant

Open the repo in Claude Code (or another agent) and it will read `CLAUDE.md` / `AGENTS.md`. Describe what you want
in plain words. Ask it to mock up screen changes first, to test in the simulated controller
(`tools/screenshots`), and to tell you what it couldn't test. Always do an air cut after installing a build.

## 5. Going back

`upstream/onefinity-1.6.6.tar.bz2` is Onefinity's untouched official package. Installing it with Upgrade via File
returns the controller to stock, settings included.

## License

GPL v2: if you share your builds, share your source too.
