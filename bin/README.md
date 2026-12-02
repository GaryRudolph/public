# bin

Small scripts that live on my `PATH`: `dotfiles/fish/conf.d/30-path-and-tools.fish` adds `~/bin` (`dotfiles/zshrc` does the same).

| Script | What it does |
| --- | --- |
| `adb-emu-kill-all` | Kills every running Android emulator found by `adb devices`. |
| `android` | Creates an AVD for an API level, starts the emulator and runs the Gradle build for a flavor and build type, logging under `.github/workflows/build`. Usage: `android <FLAVOR> <BUILD_TYPE> <API_LEVEL>`. |
| `array` | Prints an Objective-C `NSArray` of `UIImage`s built from the `*.png` files in the current directory. |
| `audio-ffmpeg` | Converts video files to a format suitable for Audi MMI 3G (Python, wraps ffmpeg). Usage: `audio-ffmpeg [options] <input> <output>`. |
| `cloc` | Count Lines of Code, Al Danial's Perl script (a vendored copy). |
| `cloc-definitions.txt` | Data file of language definitions for `cloc`, not a script. |
| `docker_clean` | Resets Docker to a clean state: stops and deletes all containers, images, networks, volumes and cache. |
| `find-missing` | Scans WebLogic logs for "included resource not found" paths, then searches site JSPs for them. Hardcoded to old Renesas paths. |
| `find-recursive` | Lists `.java` files under the current directory that contain the pattern given as the first argument. |
| `fix-vpn` | Restarts the Cisco VPN service with `sudo`. |
| `ios-build` | Builds an iOS scheme from the `OptimalTicketing` workspace. Usage: `ios-build <SCHEME> [OS_VERSION]`. |
| `lein2` | Leiningen 2.5.3 launcher script (self-installs on first run). |
| `rmm` | `rm` that moves files to the Trash on macOS, by Gary Kerbaugh (v0.0.0.5, GPL). |
| `where-c2dm` | Undocumented. A `curl` call to Google's old ClientLogin endpoint for C2DM push. |
