# Per-machine fish settings for gMacBookM5 (matches `hostname -s`).
#
# Loaded by ../config.fish after conf.d/ runs. Use this file for anything that
# is specific to *this* machine: PATH adjustments, machine-only env vars,
# overrides of values set in conf.d/, etc.
#
# This file replaces both the old `~/.zshrc-local` mechanism and any need for
# a separate `fish-local.fish` layer.
#
# Add as needed, e.g.:
#   set -gx SOMETHING_HOME /opt/something
#   fish_add_path -gP /opt/something/bin

# Antigravity IDE CLI (relocated from Antigravity's auto-edit to config.fish).
test -d $HOME/.antigravity-ide/antigravity-ide/bin
    and fish_add_path -gP $HOME/.antigravity-ide/antigravity-ide/bin
