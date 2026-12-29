# External USB Wi-Fi experiment: CP01 preflight

**Status:** development branch, resource inventory only. No firmware change, driver, USB or RF test. The first receiver experiment is receive-only on lab-owned equipment; no transmit/injection capability is in scope for this checkpoint.

## Board and toolchain

The intended hardware is a Waveshare P4 rev 3 / C5 desktop device. Three checked-in profiles are plausible until the exact board and installed build are verified. The inventory below comes from the ordered default files and partition CSVs, not from the device.

| Profile | Flash | Factory app slot | Static DRAM budget | Allowed static growth |
|---|---:|---:|---:|---:|
| p4-nano-v3-dsi | 16 MiB | 9 MiB | 250 KiB | 6 KiB |
| p4-wifi6-v3-desk | 32 MiB | 14 MiB | 250 KiB | 6 KiB |
| p4-wifi6-v3-desk-duallr | 32 MiB | 14 MiB | 250 KiB | 6 KiB |

The Nano/C5/DSI historical RAM baseline is 200,652 bytes of static DRAM (commit 75a64fd42), not a measurement of available runtime heap. There is no recorded static baseline in bench/ram-baseline.json for the two WiFi6 profiles. The recorded profile growth allowance is 6,144 bytes: reserve large buffers for a suitable memory class where possible and measure internal DMA-capable heap separately. Do not equate PSRAM with flash or usable DMA memory.

These current board profiles and bench/README.md specify IDF 5.5.4; the older sdk/esp-idf-5.4.3 release SDK and CONTRIBUTING.md also exist. Confirm the build profile and exact patched SDK with the maintainer before compiling. Do not change partition tables or flash a device for this experiment.

## Offline resource inventory

From the repository root (Python 3.10+ standard library only):

    python bench/tools/usb_wifi_preflight.py --profile p4-nano-v3-dsi
    python bench/tools/usb_wifi_preflight.py --profile p4-wifi6-v3-desk
    python bench/tools/usb_wifi_preflight.py --profile p4-wifi6-v3-desk-duallr
    python bench/tests/test_usb_wifi_preflight.py -v

The tool reads the configured defaults or an existing generated sdkconfig and reports the selected partition, existing budget, historical map baseline and local binary size when present. It refuses unknown layouts and does not write files or communicate with hardware. A local build may be selected with --build-dir. A projected size is not a firmware compatibility or OTA certification.

Seven unit tests passed against synthetic profiles/partitions. The three listed profile inventories were also checked against retrieved copies of the current repository config and board defaults. No ESP-IDF build was performed.

## Baseline before implementation

1. Pin the verified board configuration, installed firmware reference, and patched ESP-IDF toolchain. Keep the working installation and recovery image intact.
2. Build the unchanged branch using that profile into an isolated build directory. Retain the build log, binary size, linker map, and generated sdkconfig.
3. Use the existing upstream checks (examples use the probable Nano profile; substitute the confirmed profile):
   
       pwsh -NoProfile -File bench/size_gate.ps1 p4-nano-v3-dsi -Ram
       python bench/ramgate.py --config p4-nano-v3-dsi --top 5

4. Compare a future optional-component build against this known-good baseline with the same compiler, panel, peripherals, partition table and options. Record binary delta, static DRAM/IRAM delta, and actual runtime internal/DMA heap when hardware is available. Keep measurement artifacts out of Git.

## Integration boundaries

- Reuse the existing USB host owner and prove attach/detach and identity without changing radio settings first.
- Keep real hardware handling in the firmware-side service; keep the UI in a separate app and make the feature opt-in. Do not assume a .lsm module alone can own DMA or interrupts.
- Do not bundle third-party code or firmware without reviewing the exact license and provenance. No third-party driver code is included here.
- Preserve internal C5/LINK behavior. The experimental external receiver must remain distinguishable from internal Wi-Fi.
- Prove stable receive-only operation using the lab's own access points on both bands before proposing any integration.

## Remaining blockers

Exact board/profile, current local SDK and installed firmware, baseline binary and map, runtime memory observations, and physical USB/RF validation. No pull request should be opened for a purported working radio backend until the relevant evidence exists.
