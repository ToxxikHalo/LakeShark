# USB Wi-Fi CP02: identity-only hardware evidence

**Status:** offline preparation complete, awaiting physical log. No firmware modifications, live USB interrogation, chipset initialization, radio operations, or flashing have been performed.

## Target

The intended Waveshare ESP32-P4-NANO-WIFI6-DB has P4 rev 3 and ESP32-C5, and an attached LR2021 and GPS. Based on LakeShark's device guide, use p4-nano-v3-dsi as the working desktop profile pending verification of the installed firmware/build identity. Keep the LR2021 and GPS installed; do not repurpose their pins or alter the board's companion firmware.

The external adapter under test is the Alfa AWUS036ACS. Alfa documents Realtek RTL8811AU and USB identity 0bda:0811. This is an expected identity, not a determination that every hardware revision must use that identity.

Reference: https://docs.alfa.com.tw/Support/Linux/RTL8811AU/

## Why no firmware change is necessary for the first experiment

The existing file components/lakeshark/radio/usb_host.c, action_probe_dev(), logs the enumerated USB vendor/product ID, device class and link speed before handing a device to a class driver. That allows us to gather identity evidence from the current firmware without claiming an external radio driver works. The existing USB owner and other device behavior remain untouched.

## Operator test: stock working installation, no commands

1. Use the known-working desktop board on its normal USB-C connection to the PC. Record the installed LakeShark version or build identity, if exposed. Keep the existing firmware and partition table.
2. To view the raw console, close the Desktop/Studio serial session first; use the correct CH343 COM port (Windows Device Manager). The project's tools/ls_console.py uses 115200 baud. A serial terminal may use 115200, 8 data bits, no parity, one stop bit, no hardware flow control. If opening the serial port restarts the device, wait for a normal boot; do not flash or issue any reset commands.
3. Leave any unrelated USB peripherals disconnected from the board's host port. Insert the ACS into the board's USB-A (not the PC's USB-A). Wait for the log response, then unplug. If the board resets or loses power, unplug the adapter and stop the test; record the symptom.
4. Save only the relevant USB host lines locally, stripping private/sensitive information. If no log is visible, stop and report that rather than assuming the adapter failed.

Expected log shape (synthetic example, not a real hardware result):

    I (12345) usb_host: addr 2: 0bda:0811 class 0, high speed

Device class, bus address and speed are observations, not requirements inferred from the model number.

## Host-side evidence check

    python bench/tools/usb_wifi_enum_check.py usb-enumeration.log
    python bench/tests/test_usb_wifi_enum_check.py -v

The checker accepts UTF-8 or BOM-marked Windows UTF-16 text; it matches the existing descriptor-probe log format and summarizes only USB identity, device class, addresses, speed and number of matching records. It never opens a serial/USB device, emits radio commands, stores or uploads log content, or treats repeated messages as distinct attach cycles. A missing log match is inconclusive. Eight synthetic tests passed; no live board data has been examined.

CP02 is complete only when real descriptor evidence from the actual board is recorded, the identity is verified, and attach/removal did not destabilize the desktop or existing peripherals. Driver development remains separate. We do not open a working-driver PR on the basis of successful enumeration alone.
