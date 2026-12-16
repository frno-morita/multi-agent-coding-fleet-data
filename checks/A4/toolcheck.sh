#!/bin/bash
# A4 probe: report (never install) the tools a web-app build at the tag needs.
echo "rustup targets:"; rustup target list --installed 2>&1
echo "rustc: $(rustc --version 2>&1)"
echo "wasm-pack: $(wasm-pack --version 2>&1)"
echo "wasm-bindgen: $(command -v wasm-bindgen 2>&1) $(wasm-bindgen --version 2>&1 | head -1)"
echo "wasm-opt: $(command -v wasm-opt 2>&1)"
echo "node: $(node --version 2>&1)"
echo "pnpm: $(pnpm --version 2>&1)"
echo "corepack: $(corepack --version 2>&1)"
echo "chrome apps:"; ls -d "/Applications/Google Chrome.app" "/Applications/Google Chrome Canary.app" "/Applications/Chromium.app" 2>&1
echo "chrome version: $("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --version 2>&1 | head -1)"
echo "playwright: $(command -v playwright 2>&1)"
echo "pnpm store has deps?: $(ls -d "$HOME/Library/pnpm/store" 2>&1)"
echo "wasm-bindgen pinned in lock:"; grep -A1 '^name = "wasm-bindgen"$' /work/study-end/Cargo.lock
echo "wgpu pinned in lock:"; grep -A1 '^name = "wgpu"$' /work/study-end/Cargo.lock
echo "cargo registry has wgpu sources?:"; ls -d "$HOME"/.cargo/registry/src/*/wgpu-[0-9]* 2>&1 | head -3
echo "baseline header:"; head -8 /work/baseline.log
