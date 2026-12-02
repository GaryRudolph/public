# bin

Small scripts that live on my `PATH`: `dotfiles/fish/conf.d/30-path-and-tools.fish` adds `~/bin` (`dotfiles/zshrc` does the same).

| Script | What it does |
| --- | --- |
| `adb-emu-kill-all` | Kills every running Android emulator found by `adb devices`. |
| `android` | Creates an AVD for an API level, starts the emulator and runs the Gradle build for a flavor and build type, logging under `.github/workflows/build`. Usage: `android <FLAVOR> <BUILD_TYPE> <API_LEVEL>`. |
| `array` | Prints an Objective-C `NSArray` of `UIImage`s built from the `*.png` files in the current directory. |
| `docker_clean` | Resets Docker to a clean state: stops and deletes all containers, images, networks, volumes and cache. |
| `find-recursive` | Lists `.java` files under the current directory that contain the pattern given as the first argument. |
| `rmm` | `rm` that moves files to the Trash on macOS, by Gary Kerbaugh (v0.0.0.5, GPL). |
