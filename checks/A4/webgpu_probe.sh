#!/bin/bash
# A4 probe: WebGPU availability in headless Chrome on this machine.
# Uses a throwaway profile under the probe dir; opens only a local file.
P=/work/probes/A4
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
echo "chrome: $("$CHROME" --version)"
for flags in "" "--enable-unsafe-webgpu" "--enable-unsafe-webgpu --use-webgpu-adapter=swiftshader"; do
  rm -rf "$P/chrome-profile"
  out=$(timeout 60 "$CHROME" --headless=new --no-first-run --no-default-browser-check \
    --user-data-dir="$P/chrome-profile" $flags --virtual-time-budget=15000 \
    --dump-dom "file://$P/webgpu.html" 2>/dev/null | grep -o 'RESULT[^<]*')
  echo "flags=[$flags] -> ${out:-<no result>}"
done
rm -rf "$P/chrome-profile"
