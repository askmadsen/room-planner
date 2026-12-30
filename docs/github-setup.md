# Plan: put Room Planner on GitHub so it builds itself

**Goal:** you push code, GitHub builds the Windows and Linux program, and you share one link. People can download the program, or clone the code and change it.

The project already contains everything needed:
- `.github/workflows/build.yml`: the automatic build
- `packaging/RoomPlanner.spec`: the recipe for the single-file program
- `build_linux.sh` and `build_windows.bat`: the same build on your own computer
- `src/templates/`: the bundled plans, packed into the program
- `.gitignore`: keeps build output, local environments, `TODO.md` and the design drawings out of the repository
- `LICENSE`: MIT, so others may use and change it

> **Tested so far (30 Dec 2026):** the Windows program builds and starts, 3D included, and the tests pass from a fresh copy of the repository. The Linux build worked in November, but has not been tried with the new window and 3D view. The GitHub workflow itself has not run yet, so expect to fix a small thing on the first try (see step 4).

---

## 1. One-time setup (about 10 minutes)

1. Create a GitHub account if you don't have one, and install Git.
2. On github.com click **New repository**.
   - Name: for example `room-planner`.
   - **Public**: free builds, and people can download without an account. (Private repositories also work, but the free build minutes are limited and only people you invite can download.)
   - Don't tick "Add a README"; the project already has one.
3. The folder is already committed. Open a terminal in `room_planner` and run:
   ```bash
   git remote add origin https://github.com/askmadsen/room-planner.git
   git push -u origin main
   ```
4. On GitHub open the **Actions** tab. A build named *Build program* should be running. It takes about 5–10 minutes.
5. When it is green, open the run and scroll to **Artifacts**. `RoomPlanner-windows` and `RoomPlanner-linux` are the finished programs. These are kept for 30 days, so use step 2 below for the permanent download link.

## 2. Publish a version people can download (the link you share)

1. Run:
   ```bash
   git tag v1.0
   git push origin v1.0
   ```
2. Wait for the build to finish. Then the repository's **Releases** page (right-hand side of the repo page) has the version with two files:
   - `RoomPlanner-windows.exe`: double-click it.
   - `RoomPlanner-linux.tar.gz`: extract it, then run `RoomPlanner`.
3. Share the link `https://github.com/askmadsen/room-planner/releases/latest`. It always points to the newest version.

## 3. Updating later

1. Change the code, then:
   ```bash
   git add .
   git commit -m "What I changed"
   git push
   ```
   GitHub builds again automatically, so you can check that it still works.
2. For a new downloadable version, push a new tag: `git tag v1.1` then `git push origin v1.1`. The "latest" link then shows the new version.
3. People's saved plans are separate files, so they keep working with the new program.

## 4. If the first build fails

Open the failed run, click the red step and read the last lines. Likely causes:
- **A package name or Linux library is missing** (the "libraries Qt needs" step): add the missing library name to that `apt-get install` line in `build.yml`.
- **The Windows self-test fails:** open the Windows job log and send me the last 30 lines.
- **"Permission denied" when creating the Release:** on GitHub go to Settings → Actions → General → Workflow permissions, and choose *Read and write permissions*.

## 5. Before you share it publicly

- **Windows warning:** Windows shows "Windows protected your PC" for programs without a paid code-signing certificate. The README tells people to click **More info → Run anyway**.
- **Linux:** the downloaded file is built on Ubuntu 22.04, so it runs on that and anything newer.
- **Contact:** add a line to the README about how people can report problems (GitHub *Issues* work for this).

## 6. Letting others change the code

Anyone can click **Fork** or run `git clone https://github.com/askmadsen/room-planner.git`, then `./run.sh` (Linux) or `run.bat` (Windows) to start the program from source. If they send changes back (a *pull request*), GitHub builds those too, so you can see that nothing broke before you accept them.

## 7. Later options (not needed now)

- **A version you can use in the browser:** GitHub Pages can host a website but not this Qt program. It would need a separate web interface; the arrangement engine (`arranger.py`) could be reused through Pyodide. Only worth it if people ask for it.
- **No Windows warning:** needs a paid code-signing certificate.
- **A Mac version:** add `macos-latest` to the workflow. It's untested, and Macs show their own warnings for unsigned programs.
