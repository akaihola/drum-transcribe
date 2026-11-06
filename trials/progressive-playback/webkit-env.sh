# Source this before measure.py's WebKit run on a machine without a
# graphics card or sound card (agent@tinni): software EGL from mesa, and
# GStreamer, WebKit's media player, with its plugins and a silent sink.
# Needs the Claude Code sandbox off (the nix daemon; WebKit's media player
# writes to /var/tmp).
mesa=$(nix-build --no-out-link '<nixpkgs>' -A mesa)
gst=$(nix-build --no-out-link '<nixpkgs>' -A gst_all_1.gst-plugins-base -A gst_all_1.gst-plugins-good \
  -A gst_all_1.gst-plugins-bad | sed 's|$|/lib/gstreamer-1.0|' | paste -sd:)
echo "{\"file_format_version\":\"1.0.0\",\"ICD\":{\"library_path\":\"$mesa/lib/libEGL_mesa.so.0\"}}" \
  > "${TMPDIR:-/tmp}/egl-mesa.json"
export __EGL_VENDOR_LIBRARY_FILENAMES=${TMPDIR:-/tmp}/egl-mesa.json LIBGL_DRIVERS_PATH=$mesa/lib/dri \
  GBM_BACKENDS_PATH=$mesa/lib/gbm LIBGL_ALWAYS_SOFTWARE=1 GST_PLUGIN_PATH=$gst \
  GST_PLUGIN_FEATURE_RANK=fakeaudiosink:MAX LD_LIBRARY_PATH=$NIX_LD_LIBRARY_PATH
