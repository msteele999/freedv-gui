# Introduction

FreeDV GUI (or just FreeDV) is a GUI program for Linux, Windows, and
macOS for running FreeDV on a desktop PC or laptop.

This is a live document.  Notes on new FreeDV features are being added as they are developed. 

## W2MWS.27 production-versioned client (unreleased)

This manual describes preparation of `3.0.0-W2MWS.27`, following the published
unified W2MWS.26 client with both RADEV1 and RADEV2. It is not a published .27 release
or evidence of completed installer, runtime or interoperability validation.
RADEV1 is the default for fresh configurations and missing or invalid selections;
valid saved RADEV1 or RADEV2 selections are preserved. Choose the waveform in
the Control panel while stopped. Both stations must choose the same waveform.

Both modes default to `qso.freedv.org`, retaining independent Reporter settings.
The separate experimental release stream is retired for future releases; its
published notes below remain historical. See [Multiple Configurations](#multiple-configurations)
before upgrading or running more than one installation.

W2MWS.27 follows FreeDV 3.0.0 production versioning, with tag
`v3.0.0-W2MWS.27` and no development suffix. W2MWS remains an independent fork.
Official FreeDV removed RADEV1; W2MWS retains both waveforms. Product,
installation and configuration identities are unchanged. Backend and RADE
2.0.0 provide the voice pipelines and official V2 text processing; a licensed
legacy V1 text codec preserves the eight-character end-of-over callsign format.
Validation against older peers is still required for this new dependency set;
the two waveforms remain incompatible with each other over the air.

## Release Notes

W2MWS shows the current release notes on the first normal interactive startup
of a new release, after completing the Setup Wizard when it is needed. Read
and scroll the notes, then click **OK** to acknowledge the release immediately.
Closing with X or Escape leaves it unacknowledged for the next startup.

Use **Help -> Release Notes** to read the notes again at any time. Viewing them
does not reset an existing acknowledgment; OK can acknowledge an unseen
release. The active configuration retains the acknowledgment across restarts,
same-counter rebuilds and reinstalls. Separate explicit configurations retain
their own acknowledgment. Notes are embedded and work offline. Automatic notes
are suppressed for command-line processing and automated tests.

## Discontinuation of Decoded Speech (Speech-to-Text)

Decoded Speech transcription has been permanently discontinued because of its
processor and memory requirements, compatibility concerns with older processors,
and limited community adoption. The transcription window, settings, models and
processing engine are no longer included.

Historical, configuration-specific controlled Windows RADEV1 decoding benchmarks measured approximately 96% lower
application CPU utilization after removal of the transcription engine. The former
implementation incurred significant overhead even with its window closed. This
is a previously measured application CPU result, not a new performance claim
or a modem sensitivity measurement.

Users wishing to retain transcription may continue using stable
`v3.0-dev-W2MWS.21` or experimental `v3.0-dev-W2MWS-radev2.11`. These legacy releases
remain available on GitHub, but transcription will receive no further development,
maintenance or support. Normal digital voice decoding, native RADE text and
callsign functionality, and decoded-audio recording are unaffected.

# Getting Started

This section contains instructions to help you get started.

## System Requirements

The following are upstream support targets, not a claim that the .27 candidate
has completed qualification on every platform or processor. Consult the final
W2MWS release validation record for the platforms actually tested.

FreeDV is officially supported on the following operating systems and versions:

* Windows: Windows 10 and later
* macOS: macOS Big Sur (11.0) and later (ARM and Intel)
* Linux: Ubuntu 22.04 LTS and later, Fedora 42 and later

While it may be possible to execute FreeDV on additional platforms and distributions 
(especially ones similar to ones currently supported), this is not guaranteed. Any 
bugfixes required for an unsupported platform may be deferred or rejected, especially 
if there is impact to supported platforms. Requests for official support of new platforms 
should go through our existing [Feature Request process](https://github.com/freedv/freedv-gui/issues/new?template=feature_request.yml).

## Setup Wizard

Upon starting FreeDV for the first time, the Setup Wizard dialog will appear. This
is a streamlined setup process for FreeDV optimized for hardware commonly used
by amateur radio operators and is divided into four sections:

1. Receive audio,
2. Transmit audio,
2. CAT/PTT control, and
3. Reporting.

Note that you can always return to this dialog by going to *Settings->Setup Wizard*.

### Sound Card Configuration

To configure your sound card(s) using the Setup Wizard, simply select the sound device(s)
associated with your radio and the microphone and speaker devices you wish to use
to hear decoded audio as well as to transmit audio. If you're setting up a receive-only
station, you can check "Receive only" when prompted.

### CAT/PTT control

Setup Wizard supports three methods of radio control:

1. No radio control (e.g. using a VOX audio device such as SignaLink),
2. Hamlib or OmniRig CAT control, and
3. Serial port PTT control.

Simply select the option that matches your radio setup and the required fields will
appear. For Hamlib, these are typically the type of radio you're using as well as the
serial port it's connected to (or TCP/IP hostname:port). Serial port PTT control requires 
the serial port your radio is using as well as whether your radio's PTT is triggered
via the RTS or DTR pin (and the required polarity for either).

### Reporting

While not required, it is recommended to enable reporting so that others
can see who is currently receiving them. This also allows the FreeDV
application to control the radio's frequency and mode. Both sides of a contact 
must have this enabled in order for contacts to be reported. To configure 
reporting, simply enable the feature here and enter your callsign and current 
grid square/locator.

Reporting accepts amateur radio callsigns only (e.g. W1AW, 2E0ABC or 3DA0RU),
so FreeDV won't save a callsign in any other format; the box turns red when it
won't be saved. If FreeDV Reporter's server doesn't accept the callsign FreeDV has,
FreeDV says so, and the FreeDV Reporter window shows the other stations without
reporting yours.

For more information about the reporting feature, see the "FreeDV Reporting" section below.

## Advanced Setup

### Sound Card Configuration

#### Receive Only (One Sound Card)

For this setup, you just need the basic sound hardware in your computer, 
for example a microphone/speaker on your computer.

1. Open the *Settings - Edit Settings* Dialog
1. At the bottom select *RX Audio* Tab
1. In *Input To Computer From Radio* select your default sound input device (usually at the top)
1. In the *Output From Computer To Speaker/Headphones* window select your default sound output device (usually at the top)
1. At the bottom select *TX Audio* Tab
1. Check "Receive only"
1. Press OK to close the dialog

When you press Start FreeDV will start decoding any incoming signals
on the microphone input, playing the decoded audio out of your
speaker.  If no valid FreeDV signals are received, no audio will be
played.

If you connect the microphone input on your computer to your radio
receiver, you can decode off air signals.  If you have a rig
interface, try configuring that as the *From Radio To Computer*
device, with your computer's sound card as the *From Computer To
Speaker/Headphone* device.

If you don't have anyone to transmit FreeDV signals to you, try the
test wave files in the next section.

#### Transmit/Receive (Two Sound Cards)

For TX/RX operation you need to configure two sound cards, by setting
up Settings - Edit Settings *TX Audio* and *RX Audio* tabs.

When receiving, FreeDV off-air signals **from** your radio are decoded
by your computer and sent **to** your speaker/headphones, where you
can listen to them.

When transmitting, FreeDV takes your voice **from** the microphone,
and encodes it to a FreeDV signal in you computer which is sent **to**
your radio for transmission over the air.

Tab | Sound Device | Notes
--------------- | ---------------------------------------------- | ----------------------------------------------
Receive Tab | Input To Computer From Radio | The off air FreeDV signal **from** your radio rig interface to your computer
Receive Tab | Output From Computer To Speaker/Headphones | The decoded audio from your computer to your Speaker/Headphones
Transmit Tab | Input From Microphone To Computer | Your voice from the microphone to your computer
Transmit Tab | Output From Computer To Radio | The FreeDV signal from your computer sent **to** your rig interface for TX

#### Changing Audio Devices

If you change audio devices (e.g. add or remove sound cards, USB hardware), it's a good idea to check the Settings > Edit Settings > RX Audio or TX Audio dialog before pressing **Start**, to verify the audio devices are as expected. This is particularly important if any audio devices e.g. Headsets, USB Sound Cards, or Virtual Cables have been disconnected since the last time FreeDV was used.

Hitting **Refresh** in the lower left hand corner of the Settings > Edit Settings > RX Audio or TX Audio will normally update the audio devices list. Keeping a screen shot of a known working configuration will be useful for new users. Unexpected audio configuration changes may also occur following a Windows updates.

Another solution is to re-start FreeDV and check Settings > Edit Settings > RX Audio or TX Audio again after changing any audio hardware.

#### Devices Moved by the Sound Server (Linux)

On Linux, the sound server (PipeWire or PulseAudio) can move FreeDV's audio to another device while FreeDV is running. It does this when a device is unplugged or stops working, including when a USB device can't start because there isn't enough USB bandwidth available. You can also move FreeDV's audio yourself with an audio mixer such as pavucontrol. FreeDV follows these moves and saves the new devices in its settings, so it'll use them the next time it starts. When this happens, FreeDV shows which of its audio streams were moved and to which devices.

If you didn't request the move, select the correct devices again in Settings > Edit Settings > RX Audio or TX Audio. If moves keep happening with USB audio devices, see [Several USB Audio Devices on One Hub](#several-usb-audio-devices-on-one-hub) below.

#### Several USB Audio Devices on One Hub

If your radio's built-in sound card and other USB audio devices (e.g. a USB headset, microphone or speakers) are plugged into the same USB hub, there may not be enough USB bandwidth for all of them at once. Many hubs share one 12 Mbit/s link among all of the older "full speed" devices plugged into them, and FreeDV can have up to four audio streams open at the same time. When there isn't enough bandwidth, a device fails to start or stops partway through:

* On Windows, FreeDV reports an audio error, for example error -2004287484 (the device is no longer available).
* On Linux, the sound server moves FreeDV's audio to another device (see above). Messages containing "Not enough bandwidth" in the output of `sudo dmesg` confirm the cause.

Plugging your radio directly into the computer, with the other audio devices on a different port, normally fixes it. A hub with a transaction translator for each port (often described as "multi-TT") also helps.

### CAT/PTT Configuration

The Settings->Edit Settings->Rig Control dialog supports three different ways to control PTT on
your radio:

+ VOX: sends a tone to the left channel of the Transmit/To Radio sound card
+ Hamlib: support for many different radios via the Hamlib library and a serial port (or via TCP/IP for some devices, e.g. SDRs or FLrig/rigctld).
+ Serial Port: direct access to the serial port pins

You may also optionally configure an additional serial port for PTT input.
This can be useful for interfacing devices like foot switches to 
FreeDV. If configured, FreeDV will switch into transmit mode (including
sending the needed Hamlib or serial commands to initiate PTT) when it
detects the configured signal.

Once you have configured PTT, try the **Test** button.

While the modem is running and receiving, **Test PTT** reuses the connected
controller instead of opening a second connection to the same radio or serial
port. Save any changed PTT settings with **Apply** before testing. Testing is
unavailable during transmission, Tune or voice-keyer operation. These safeguards
do not establish a fix for a particular radio's connection or shutdown problem.

Serial PTT support is complex.  We get many reports that FreeDV
PTT doesn't work on a particular radio, but may work fine with other
programs such as Fldigi.  This is often a mismatch between the serial
parameters Hamlib is using with FreeDV and your radio. For example you
may have changed the default serial rate on your radio. Carefully
check the serial parameters on your radio match those used by FreeDV
in the PTT Dialog.

Also see [Common Problems](#common-problems) section of this manual.

#### Hamlib

Hamlib comes with a default serial rate for each radio.  If your radio
has a different serial rate change the Serial Rate drop down box to
match your radio.

Hamlib also chooses how the serial port's flow control is handled, which
for some radios means waiting for a CTS line that never comes: USB to
serial interfaces often carry only the TX, RX and ground wires.  If FreeDV
times out while connecting to a radio that works with other programs,
change the Serial Handshake drop down box to "None".  "Default" leaves
whatever Hamlib has for the radio in place.  Importing settings from WSJT-X
(or WS, JTDX or JS8Call) in the Setup Wizard brings its handshake setting
across too.  With "None" or "XONXOFF", FreeDV also turns the serial port's
RTS line off, as some radios transmit while it's on; check "Force RTS"
if your interface needs it (for example, to power it).

When **Test** is pressed, the "Serial Params" field is populated and
displayed.  This will help track down any mismatches between Hamlib
and your radio.

If you are really stuck, download Hamlib and test your radio's PTT
using the command line ```rigctl``` program.

#### Icom Radio Configuration 

If using an Icom radio, Hamlib will use the radio's default CI-V address
when connecting. If this has been changed, you can specify the correct
address in the "Radio Address" field (valid values are 00 through FF
in hexadecimal). 

Note that "00" is the "wildcard" CI-V address. Your radio must have the 
"CI-V Transceive" option enabled in order for it to respond to commands
to that address. Otherwise, FreeDV must be configured to use the same
CI-V address as configured in the radio. For best results, ensure that
there are no other Icom/CI-V capable devices in the chain if 
"00"/"CI-V Transceive" is used.

#### Changing COM Port On Windows

If you change the COM port of a USB-Serial device in Device Manager,
please unplug and plug back in the USB device.  Windows/FreeDV won't
recognize the device on the new COM Port until it has been
unplugged/plugged.

## Test Wave Files

The bundled `wav/all_radev1.wav` contains a RADEV1 test signal. Use RADEV1
for this recording; it is not a RADEV2 test file. Installed WAV files are in
the following locations depending on platform:

| Platform | Typical Location                                             |
|----------|--------------------------------------------------------------|
| Windows  | C:\\Program Files\\FreeDV W2MWS\\share\\freedv-gui\\wav  |
| Linux    | /usr/share/freedv-gui/wav or /usr/local/share/freedv-gui/wav |
| macOS    | See https://github.com/freedv/freedv-gui/tree/master/wav    |

To play a test file, first select its matching waveform while stopped and press Start. Then
choose a file using "Tools > Start Play File - From Radio...".  You should
then hear decoded FreeDV speech.

These files will give you a feel for what FreeDV signals sound like,
and for the basic operation of the FreeDV software.

## Sound Card Levels

Sound card levels are generally adjusted in the computer's Control
Panel or Settings, or in some cases via controls on your rig interface
hardware or menus on your radio. In-app adjustments can also be done
using the **TX Attenuation** control on the right-hand side of the main
window. The `<<` and `>>` buttons adjust by 1.0 dB and the `<` and `>`
buttons adjust by 0.2 dB; the mouse scroll wheel can also be used to 
generate 0.2dB steps whilst hovering anywhere over the TX Attenuation
control area. Values below 0 dB attenuate the transmit signal.

When FreeDV is running, you can observe the sound card signals in the
main window tabs (From Radio, From Mic, To Mod, To Speaker).

1. On receive, FreeDV is not very sensitive to the **From Radio**
level; adjust so that the Level meter is around 75% scale and not clipping.

1. The transmit level from your computer to your radio is important.
On transmit, adjust your level so that the ALC is **just** being
nudged.  More **is not better** with the FreeDV transmit signal.
Overdriving your transmitter will lead to a distorted transmit signal, and
a poor SNR at the receiver.  This is a very common problem.

   Right-clicking on the **TX Attenuation** control top row opens a context menu
   with the following options for the currently active amateur band:

   * **Enable auto-save of TX atten for [band]** — saves the current level for
     that band and enables automatic saving whenever the band is left or the
     program is closed. The menu item changes to **Disable auto-save of TX atten
     for [band]** once enabled, which removes the saved value and stops auto-saving.
   * **Restore TX atten level for [band]** — reverts the attenuation to the last
     auto-saved value for that band, useful for recovering a known good level
     after experimenting during a session.
    
   The **Control** panel (right-hand side) contains a **Tune** button which outputs a continuous 1500 Hz carrier for antenna matching, netting etc.
   While Tune is active the TX Attenuation controls adjust the tune signal level rather than the normal transmit level.

   Right-clicking the Tune button opens a context menu with the following options:
   * **Set tune output to minimum (-30 dB)** — immediately sets the tune attenuation to its lowest output level without transmitting, useful for safe low-power antenna tuner testing.
   * Per-band **Enable/Disable auto-save** and **Restore** options, similar to those described above for TX attenuation (shown only when a band is known).
   
   FreeDV will automatically detect band changes (via Hamlib or OmniRig CAT, or manual
   frequency entry) and load any saved attenuation value for the new band.
   When a band is left the current values for that band are saved immediately.
   
 1. Make sure your transmitter can handle the continuous power output used for
 digital voice, and reduce the power if necessary. Legacy 700D/700E power
 examples are not specifications for RADEV1 or RADEV2.

1. Adjust the microphone audio using your operating system's volume settings so the peaks are not clipping, 
and the average is about 75% of max scale on the Level meter. If additional adjustments are needed, the "Mic Level"
slider on the right hand side of the main window will allow you to adjust audio levels +/- 20 dB. The "From Mic" tab 
will show audio after Mic Level adjustments, but before AGC (if enabled). If additional adjustments are performed,
the peaks in this plot should not exceed approximately +/- 0.5.  

1. AGC is enabled by default and is recommended that it remain on. If desired, it can be disabled by going to Tools->Filter Audio.
The "To Mod" plot shows the audio that will ultimately be transmitted out over the air, after AGC (if enabled) processing.

## Audio Processing

FreeDV likes a clean path through your radio.  Turn all audio
processing **OFF** on transmit and receive:

+ On receive, DSP noise reduction should be off.

+ On transmit, speech compression should be off.

+ Keep the receive audio path as "flat" as possible, no special filters.

+ FreeDV will not work any better if you band pass filter the off air
received signals.  It has its own, very tight filters in the
demodulator.

## USB or LSB?

Default digital operation uses USB or DIG-U, independent of band, unless a
reported station sideband is being followed. The stopped-only **Radio Sideband**
selector also offers an explicit **LSB** preference. Match the other station's
sideband and choose the dial frequency yourself. See
[Radio sideband and safe QSY](#radio-sideband-and-safe-qsy) for CAT details.

With CAT enabled, FreeDV displays radio mode readback; an unexpected mode is
shown in red. The Radio Sideband status distinguishes confirmed modes from
**Unknown** and **CAT Off**. Command submission is not confirmation of the
radio's actual mode.

The existing **Switch to Analog/Digital** control can change sideband under
Default behavior. With CAT frequency-and-mode control enabled, switching from
digital USB to analog LSB adds 3 kHz to keep the same passband; the reverse
switch subtracts it. This is conditional on actually changing sideband and is
not applied by the explicit LSB override. It is existing operator-triggered
analog/digital behavior, not a release upgrade, saved-frequency migration or
RADEV1/RADEV2 waveform-selection adjustment.

## Transceiver Filters

For most FreeDV use, your radio's receive and transmit filters should be set to the widest possible (typically around 3 kHz). 
This allows easy switching between analog mode as well as the various FreeDV modes. There has not been any testing done to
definitively confirm whether narrower bandwidths help with reception of FreeDV. Additionally, FreeDV already performs its own 
transmit filtering, so using additional narrow filtering on the radio will likely have little benefit (again, untested).

# Voice Keyer

The Voice Keyer Button on the front page puts FreeDV and your radio into 
transmit, reads a wave file of your voice to call CQ, and then switches to 
receive to see if anyone is replying.  If you press the space bar or click
the XMIT button, the voice keyer stops.  If a signal with a valid sync is 
received for a few seconds the voice keyer also stops.

The Audio tab inside Settings-Edit Settings can be used to select the wave file, set 
the RX delay, and number of times the TX/RX cycle repeats.

Additional options are also available if you right-click on the Voice Keyer button:

* "Use another voice keyer file": Allows you to trigger the voice keyer using a different file from the one configured in Settings->Edit Settings.
* "Record new voice keyer file": Triggers transmit and records your microphone audio to a file that you select. Pushing the Voice Keyer button will stop recording.
* "Monitor transmitted audio": Allows monitoring of audio while transmitting the voice keyer file. If enabled, a checkmark will appear next to this option.

# Monitoring TX Audio

FreeDV has the ability to monitor transmit audio. This can be useful for adjusting 
microphone filters when your radio is plugged into a dummy load. To enable this,
right-click on the XMIT button and choose "Monitor transmitted audio". A checkmark
will appear next to this menu option when enabled.

# Quick Record

To quickly record incoming signals from the radio, a 'Record' button is provided
in the main window. Clicking this button opens a dialog that lets you choose what
to record:

* "Off Air": records the raw audio coming in from the radio (while transmitting,
  the modulated audio being sent to the radio instead). Files are named
  "FDV_FromRadio" followed by the current date and time, plus an optional suffix.
* "Decoded": records the decoded audio coming out of the demodulator. Files are
  named "FDV_FromDecoder" in the same way. Decoded recordings can optionally be
  saved as MP3.
* "Both": records both of the above at the same time to two separate files, both
  as 16-bit 48 kHz WAV. Note that the decoded recording only starts once the
  modem syncs, and lags the off-air recording by the modem's processing delay,
  so the two files can be aligned in an audio editor. While transmitting in
  half-duplex mode the decoded recording is silent (or contains the monitored
  microphone audio if "Monitor transmitted audio" is enabled).

Clicking 'Record' again will stop recording (all active files if "Both" was
chosen).

All recordings are 16-bit, 48 kHz, mono.

The Audio tab inside Settings-Edit Settings allows control of where these recordings are
saved. By default, this is inside the current user's Documents folder.

# Multiple Configurations

## Upgrading and running multiple installations

The unified Windows installer retains the stable **FreeDV W2MWS** installation,
registry and shortcut identities. It is intended to update that product; it does
not automatically uninstall the separately installed experimental Windows
application. These are source-derived expectations, pending validation of the
new installer and actual upgrade paths.

Stable and experimental W2MWS already share configuration storage. An existing
valid RADEV2 selection is retained, while fresh, missing or invalid selections
default to RADEV1. Upgrading does not copy settings into a new private namespace.
Multiple macOS application copies likewise do not create independent settings.
Close other copies before changing settings or upgrading: simultaneous copies
can overwrite shared settings, with the last save winning.

Back up the actual configuration storage, every explicit profile you use, and
the shared last-used-profile state before upgrading, with all copies closed.
**Settings > Export Configuration...** exports settings known to the application;
it is useful, but is not a guarantee that every stored key or the separate
last-used-profile state is captured. Retain a full backup of the storage below.

## Default storage and shared profile-selection state

Windows stores the default configuration under the current user's registry key:

`HKEY_CURRENT_USER\Software\CODEC2-Project\FreeDV`

The shared last-used-profile selection is in the sibling key:

`HKEY_CURRENT_USER\Software\CODEC2-Project\FreeDV-State`

On macOS the corresponding files are:

* `~/Library/Preferences/FreeDV Preferences`
* `~/Library/Preferences/FreeDV-State Preferences`

On Linux with the bundled wxWidgets, the main configuration is
`$XDG_CONFIG_HOME/freedv/freedv.conf`, normally
`~/.config/freedv/freedv.conf`. The existing startup migration copies the legacy
`~/.freedv` when the new file is not readable and the legacy file is readable.
Older system-wxWidgets builds can still use `~/.freedv`.

The Linux last-used-profile state normally resides in
`$XDG_CONFIG_HOME/FreeDV-State.conf` (normally `~/.config/FreeDV-State.conf`),
without the `freedv` subdirectory. Legacy/default-layout paths can instead use
`~/.FreeDV-State`; retain that file too if present. File layout depends on the
wxWidgets build and startup configuration. `XDG_CONFIG_HOME` defaults to
`~/.config`. These paths describe application configuration, not audio recordings.

## Explicit profiles

Use **Settings > Use Configuration...** while stopped to select a settings
file. It does not replace the default configuration. The selection is remembered
in shared state and used next time; **Settings > Load Default Configuration**
clears that selection. These commands are in Settings, not Tools. On macOS,
wxWidgets places **Edit Settings...** in the application menu.

For an explicit startup override, the command-line option is `-f` or `--config`
followed by a filename. Use an absolute path and quote paths containing spaces.
The option selects that run's profile; the menu's remembered profile is separate.
Separate profile files do not isolate the shared last-used-profile state.

For example, in Windows PowerShell (adjust the installation path if necessary):

```powershell
& 'C:\Program Files\FreeDV W2MWS\bin\freedv.exe' `
  -f 'C:\Hamradio\IC7300.conf'
```

For a Windows shortcut, quote the executable and profile paths separately in
its Target field:

```text
"C:\Program Files\FreeDV W2MWS\bin\freedv.exe"
```

Append ` -f "C:\Hamradio\IC7300.conf"` to that same Target line.

On Linux:

```bash
freedv -f "$HOME/Hamradio/IC7300.conf"
```

On macOS, invoke the executable inside the installed application bundle:

```bash
"/Applications/FreeDV W2MWS.app/Contents/MacOS/FreeDV" \
  -f "$HOME/Hamradio/IC7300.conf"
```

Choose different profile files for different radios and avoid concurrent writes
to a shared profile. Back up those files as well as the platform's shared state.

# FreeDV Reporting

FreeDV has the ability to send FreeDV signal reports to various online spotting services
by enabling the option in Settings-Edit Settings (in the Reporting tab) and specifying your callsign 
and Maidenhead grid square. When enabled, this causes FreeDV to disable the free form **Txt Msg** 
field and only transmit the **Callsign** field. As this uses a different encoding format 
from the free-form text field, both sides of the contact must have this enabled for the 
contact to be reported.

FreeDV validates the received information before submitting a position report. This 
is to ensure that FreeDV does not report invalid callsigns to the service (e.g. ones that don't exist 
or that correspond to real non-FreeDV users). However, if the reporting function is disabled,
all received text will display in the main window even if it has errors.

The following services are currently supported and can be individually enabled or disabled
along with the reporting feature as a whole:

* [PSK Reporter](https://pskreporter.info/) (using the "FREEDV" mode)
* [FreeDV Reporter](https://qso.freedv.org/) -- also accessible via the Tools->FreeDV Reporter menu option.

"Force RX Only reporting" advertises this station as receive-only on FreeDV
Reporter and suppresses its TX reports there. It does not disable XMIT, the
voice keyer or keyboard PTT when the audio configuration supports transmission.
A receive-only audio configuration still cannot transmit. This applies to both
RADE modes, including when the Reporter connection is re-established.

The frequency that FreeDV reports is set by changing the "Report Frequency" drop down box in the main window. This 
is either in kilohertz (kHz) or megahertz (MHz) (configurable by going to Settings->Edit Settings->Rig Control and checking
or unchecking "Frequency entry in kHz") and will turn red if the entered value is invalid. If Hamlib support is 
also enabled, this frequency will automatically remain in sync with the current VFO on the radio (i.e. if the 
frequency is changed in the application, the radio will also change its frequency). Double-clicking on users in 
the Tools->FreeDV Reporter window will also cause this frequency to change to match the other user.

With Hamlib or OmniRig enabled (and "Manual Frequency Reporting" turned off), FreeDV also reports which sideband
(USB or LSB) the radio is on. Other stations' sidebands, where their versions of FreeDV report them, are shown after
their frequencies in the Tools->FreeDV Reporter window (e.g. "14.2360 USB") and on the FreeDV Reporter website.
Double-clicking a station that reports its sideband, or accepting its QSY request, also puts the radio on that
sideband (in the radio's data mode, e.g. LSB-D, unless "Use USB instead of DIGU" is checked in Settings) for as long as
FreeDV stays on that frequency, even if that isn't the sideband usually used on that band (e.g. LSB on 20 meters). A QSY
request you send tells the other station which sideband you're on.

With frequency control and save/restore enabled, pushing Start requests the saved reporting frequency,
and Stop restores the original frequency. Mode restoration also requires frequency-and-mode control;
frequency-only control does not restore or change the mode. To leave the radio's frequency alone instead (FreeDV shows the radio's current
frequency on Start, and the radio stays where it is on Stop), uncheck "Save and restore the frequency on start and stop"
in Settings->Edit Settings->Rig Control. This applies to both Hamlib and OmniRig.

## Radio sideband and safe QSY

Choose **Default** or **LSB** under **Radio Sideband** while stopped. Selection
alone saves the preference; it does not tune the radio or change the reporting
frequency. Both stations must use matching sidebands. The operator chooses the
LSB dial frequency; selecting it does not add dial compensation. This release
does not introduce an automatic migration of saved frequencies.

Reporter station selection and QSY follow the reported sideband when available,
subject to enabled CAT frequency/mode controls. Frequency-only control leaves
mode selection to the operator. Delayed CAT readback from before a requested frequency change is filtered to
avoid reverting the displayed frequency. Obsolete controller/session callbacks
are rejected. CAT mode status
uses confirmed readback, not an assumption that a command succeeded. A failed
readback invalidates that confirmation; check the displayed state before TX.
Existing TX, Tune and voice-keyer safeguards remain in force.

For receive-side lower-sideband requests, Hamlib attempts DIG-L (LSB data mode)
and can fall back to LSB if that mode is unsupported. Fallback is confirmed by
readback and does not prove support for transmitting in an unconfirmed mode.
An intermittent Hamlib protocol error is not claimed to be fixed by improved
error messages or notification recovery.

*Note: in some setups (such as when using ALE), it is not preferred to have the reporting frequency automatically be 
in sync with the radio. For example, in the case of ALE, the radio's frequency changes multiple times per second while
waiting for a contact, which is faster than FreeDV can pull the latest from the radio (every five seconds). This can 
be disabled by enabling "Manual Frequency Reporting" in Settings->Edit Settings.*

The FreeDV Reporter window includes a **Message:** field that allows you to broadcast a
short status message (such as your location, antenna, or current activity) to other FreeDV
Reporter users. Type a message and click **Send** to broadcast it, or **Clear** to remove
the current message.

*Note: messages are only broadcast when reporting is enabled in Settings->Edit Settings->Reporting
and the **Reporting** toggle button in the main window is on.*

Messages are not saved automatically. To save a message for later reuse, right-click the
**Send** button to open a context menu with the following options:

* **Send and save message** — broadcasts the message and adds it to the saved list
* **Only save message** — adds the message to the saved list without sending it

Saved messages are kept in a drop-down list of up to 15 entries, sorted alphabetically.
Click the arrow on the **Message:** field to view and select from saved messages.
Right-clicking on any entry in the list opens a context menu with options to:

* **Add** a new message to the list
* **Edit** the selected message
* **Delete** the selected message from the list

FreeDV will also show the callsigns of previously received signals. To view those, click on the arrow
next to the last received callsign at the bottom of the window. These are in descending order by time
of receipt (i.e. the most recently received callsign will appear at the top of the list).

# QSO Logging

FreeDV supports integration with external logging utilities that support the WSJT-X logging protocol (for example,
[KLog](https://github.com/ea4k/klog). This can be enabled by going to Settings->Edit Settings->Reporting and enabling 
the "Enable QSO Logging" option. By default, it sends packets to "localhost" (127.0.0.1) port 2237, but this
can be changed if the logging computer is elsewhere on the network.

As WSJT-X does, FreeDV sends each logged contact both as a "QSO Logged" message and as a "Logged ADIF" message
(an ADIF record of the contact, with mode DIGITALVOICE and submode FREEDV). Some logging programs, such as
Log4OM, save contacts from the latter: in Log4OM, make sure that the option to import QSOs from WSJT-X's
ADIF message (JT message #12) is enabled for the UDP connection that FreeDV sends to.

Once FreeDV decodes a callsign, it will appear in the drop-down list on the bottom of the main window. To log
this contact (or any other contact received by the application), simply choose that callsign from the list and
click the "Log QSO" button on the left side of the window. You will then see a dialog box that will let you 
enter any additional information about the contact. Upon clicking the OK button, this information will be 
transmitted to your logging tool.

You can also log a contact if they're using FreeDV Reporter. Simply left-click on a row in the FreeDV Reporter
window and then click on the Log QSO button. This will autofill the callsign, grid square/locator and frequency
from the FreeDV Reporter servers in the dialog box.

The last selected logging source (either the FreeDV Reporter window or the drop-down callsign list at the bottom
of the main window) is used for auto-filling of logging data. This is to avoid confusion (for instance, if a row 
in the main window is selected but it's intended to log from FreeDV Reporter instead).

# Time-Out Timer (TOT)

FreeDV contains a built-in time-out timer (TOT) that prevents the radio from transmitting for longer than the configured
period. By default, this is enabled and set to 180 seconds (3 minutes). Fifteen seconds prior to the timeout firing,
a window will appear along with a beep in your configured speakers or headset to allow you to either reset the timer
or finish up your transmission. 

If you desire a different timeout or want to disable the TOT, you can do so by going to Settings->Edit Settings->Rig Control
and changing the TOT related options in that tab.

# FreeDV Modes

The following table is a guide to the different modes, using
analog SSB and Skype as anchors for a rough guide to audio quality:

Mode | Min SNR | Fading | Latency | Speech Bandwidth | Speech Quality
--- | :---: | :---: | :---: | :---: | :---:
SSB | 0 | 8/10 | low | 2600 | 5/10
RADEV1 | -2 | 8/10 | medium | 8000 | 7/10
RADEV2 | -5 | 8/10 | low | 8000 | 7/10
Skype | - |- | medium | 8000 | 8/10

The Min SNR is roughly the SNR where you cannot converse without
repeating yourself.  The numbers above are on channels without fading
(AWGN channels like VHF radio).  For fading channels the minimum SNR
is a few dB higher. The Fading column shows how robust the mode is to
HF Fading channels, higher is more robust.

The RADEV2 figures above are upstream-documented mode characteristics; the
RADEV1 figures are retained from the existing W2MWS guide. They are distinct
from the application CPU-utilization benchmarks described in the README.

## FreeDV RADEV1 and RADEV2

The unified W2MWS client retains both modes. Fresh configurations and missing
or invalid saved selections default to RADEV1; valid saved selections are retained. Select RADEV1 or RADEV2
while the modem is stopped; the selection persists across application sessions.
Mode changes are locked while the modem is starting, running or stopping.
Both modes default to the production FreeDV Reporter server, `qso.freedv.org`,
as confirmed by K6AQ for the official RADE V2 release. The modes are not
compatible over the air. RADEV1 carries up to eight callsign characters at end
of over; RADEV2 streams longer compound callsigns of up to 32 characters alongside the
voice. Both stations must select the same mode; there is no automatic on-air
mode detection.

In .27, both modes use backend/RADE 2.0.0 voice processing. RADEV1 retains
the legacy callsign encoding and decoding through a separate compatibility
codec. RADEV2 uses official backend text processing, including synchronization
and reassembly. A short over may end before a V2 callsign has been decoded;
longer compound callsigns require more receive time. This source transition is
not itself proof of new/old peer interoperability or a measured performance gain.

RADEV1 and RADEV2 keep independent Reporter hostname fields in Settings.
The application automatically migrates and saves a RADEV2 hostname that is
exactly the former default, `reporter-radev2.k6aq.net`, to `qso.freedv.org`.
Other custom hostnames, including a blank value, remain unchanged; the RADEV1
setting is not migrated. Switching modes while stopped replaces the Reporter
connection even when both settings use the same server. Reports identify the
active modem mode; sharing the server does not make the two modes compatible
over the air.

In RADEV2, the spectrum and waterfall can show tuning arrows when a signal
is outside the receiver's acquisition range. These indicators do not apply
to RADEV1. Plot tuning controls and persisted workspace layouts remain
available in both modes and in both Independent and Notebook workspaces.
Double-click either plot to adjust tuning; middle-click to re-center it.

Decoded Speech speech-to-text transcription has been permanently discontinued
in W2MWS. Normal digital voice decoding and native RADE text/callsign handling
are unaffected. The [README discontinuation notice](README.md#discontinuation-of-decoded-speech-speech-to-text)
describes the controlled Windows RADEV1 CPU benchmark, legacy releases and
end of transcription support.

This unified W2MWS client supports both RADEV1 and RADEV2. The table
describes radio-channel performance, not application CPU utilization.

RADE is a new mode with state-of-the-art performance, it is a contraction of Radio AutoencoDEr so-named because the modulation encoding uses a Machine-Learning method where the modulation and demodulation are achieved by training on a large number of speech samples over a modelled radio channel with typical propagation disturbances in phase and amplitude as found in HF radio. The speech is synthesised using the FARGAN neural vocoder (Frame-wise Auto-Regressive GAN) where GAN is a Generative Adversarial Network).

Unlike the previous FreeDV modes which all use QPSK modulation, the RADEV2 modulation produces an analog phase-amplitude output without defined constellation points. It has been chosen as it offers a combination of high speech quality together with reduced RF bandwidth and good resistance to fading and multipath HF radio channels.

When using RADEV1 or RADEV2, the squelch settings in the main window are ignored. Instead, FreeDV only passes decoded audio if it's able to synchronize with the incoming signal.

# Tools Menu

## Tools - Filter Audio

This section describes features on Tools-Filter Audio.

Control | Description
 -------------------------- | ------------------------------------------------------------------------ |
Noise Suppression | Enable noise suppression, de-reverberation, AGC of mic signal using the Speex pre-processor

Auto EQ (Automatic Equalization) adjusts the input speech spectrum to best fit the speech codec. It can remove annoying bass artifacts and make the codec speech easier to understand.

Bass/Mid/Treble (for both microphone and speaker) can also be adjusted here, either with the arrow keys or your
mouse. A graph displaying the frequency response of the signal based on your current settings will display in
this window as well.

* [Blog Post on Auto EQ Part 1](http://www.rowetel.com/?p=6778)
* [Blog Post on Auto EQ Part 2](http://www.rowetel.com/?p=6860)

## Settings - Edit Settings

Settings can be changed while FreeDV is running, and take effect when OK or Apply is pressed:

* Changes to the sound devices, or to the FIFO size, briefly restart the audio. Recordings and file playback are stopped, and FreeDV needs to sync again.
* Changes to CAT control, PTT or frequency/mode control reconnect to the radio. As when FreeDV stops and starts, the radio may first go back to the frequency it had before FreeDV was started, and is then set to FreeDV's frequency.
* Changes to reporting reconnect to PSK Reporter, FreeDV Reporter and the other reporting services.

While transmitting (or using the voice keyer or Tune), changes like these are saved but only applied once FreeDV is back on receive. The Setup Wizard and the configuration import and reset options remain unavailable until FreeDV is stopped.

Settings pages scroll when the available window space is limited. The running
session notice and **Test PTT** remain part of that layout; use the page scrollbar
to reach controls on smaller displays.

### Modem Options

Control | Description
 ------------------------------ | ----------------------------------------------------------------------------- |
Clipping | Increases the average power. Ensure your transmitter can handle high RMS powers before using!
TX Band Pass Filter | Reduces TX spectrum bandwidth

# Helping Improve FreeDV

If you have an interesting test case, for example:

1. FreeDV working poorly with a particular person or microphone.
1. Poor over the air performance on a fast fading channel.
1. Problems with sync on strong signals.
1. A comparison with SSB.

Please send the developers an off air recording of the signal.  FreeDV can record files from your radio using the Record button (choose From Radio).  A recording of 30 to 60 seconds is most useful.

With a recording we can reproduce your exact problem.  If we can reproduce it we can fix it. Recordings are much more useful than anecdotes or subjective reports like "FreeDV doesn't work", "SSB is better", or "On 23 December it didn't work well on grid location XYZ".  With subjective reports problems are impossible to reproduce, cannot be fixed, and you are unlikely to get the attention of the developers.

# Multiple Panes in GUI window

## W2MWS Workspaces

Use the **Workspace** selector to choose **Notebook** or **Independent**. Notebook
keeps the signal displays in the main window; Independent places them in separate
windows alongside the Control window. Return to receive and stop any voice-keyer
operation before switching. Display visibility controls remain available, and
the selected workspace and window geometry are saved across sessions.

Choose **System**, **Light** or **Dark** using the Appearance selector. System
follows the operating system appearance. Workspace, geometry and appearance
settings are retained across sessions.

The FreeDV Reporter and Callsign Watchlist remain available in both workspaces.
In Reporter, choose **Watchlist > Open Callsign Watchlist** to manage callsigns and
view their Reporter presence and observation history. **Add to Watchlist** and
**Remove from Watchlist** are also available from Reporter's callsign context
menu. See the [Callsign Watchlist guide](https://github.com/msteele999/freedv-gui/blob/w2mws/docs/CALLSIGN_WATCHLIST.md)
for details.

## Notebook Panes

It is possible to have multiple panes opened within the GUI window for example, to observe both the Waterfall and Spectrum Tabs. New panes may be added above, below, left or right of existing panes.

A new visible pane is created by hovering the cursor over the required Tab, click and hold the left mouse button and drag the Tab to the required position and releasing the mouse button. If currently two panes are stacked vertically a third pane may be added either beside either pane or to the left/right of both panes.  If the Tab is required adjacent to both panes then it must be dragged to the left/right of the junction of the existing Tabs.

As the Tab is dragged into position a faint blue/gray image will show the position to be occupied by the pane. Panes may be relocated back to the menu bar by a similar process.

Tabs can be resized as required by hovering the cursor over the border and clicking and holding the left mouse button and dragging to required size.

By default, the tab layout is not saved. However, by enabling experimental features (see [Experimental Features](#experimental-features)), experimental support for
saving and restoring the tab layout will be enabled. This has not been well tested and may have hidden bugs or other issues.

![Multiple Panes](contrib/multiple_panes.png)

# Advanced/Developer Features

## Stats Window

Located on the lower left hand side of the main screen.

Term | Notes
--- | --- |
Bits | Number of bits demodulated
Errs | Number of bit errors detected
Resyncs | Number of times the demodulator has resynced
ClkOff | Estimated sample clock offset in parts per million
FreqOff | Estimated frequency offset in Hz
Sync | Sync metric

The sample clock offset is the estimated difference between the
modulator (TX) and demodulator (RX) sample clocks.  For example if the
transmit station sound card is sampling at 44000 Hz and the receive
station sound card 44001 Hz, the sample clock offset would be
((44000-44001)/44000)*1E6 = 22.7 ppm.

## Sound Card Debug

These features were added to help diagnose sound card issues during development.

### Settings - Edit Settings dialog:

Debug FIFO and PortAudio counters: used for debugging audio
problems.  

The PortAudio counters (PortAudio1 and PortAudio2) should not
increment when running in TX or RX, as this indicates samples are
being lost by the sound driver which will lead to sync problems.

The Fifo counter outempty1 counter should not increment during
TX, as this indicates FreeDV is not supplying samples fast enough to
the PortAudio drivers.  The results will be resyncs at the receiver.

Check these counters by pressing Start, then Reset them and observe
the counters for 30 seconds.

If the PortAudio counters are incrementing on receive try:

  1. Adjusting framesPerBuffer; try 0, 128, 256, 512, 1024.

  1. Shut down other applications that might be using audio, such as
  Skype or your web browser.

  1. A different sound card rate such as 44.1kHz instead of 48kHz.

  If the outempty1 counter is incrementing on transmit try increasing
  the FifoSize.

  The txThreadPriority checkbox reduces the priority of the main txRX
  thread in FreeDV which may help the sound driver thread process
  samples.

  The txRXDumpTiming check box dumps timing information to a console.
  Each number is how many ms the txRXThread took to run.

  The txRXDumpTiming check box dumps the number of samples free in the
  TX FIFO sending samples to the TX.  If this hits zero, your TX audio
  will break up and the RX will lose sync.  TX audio break up will
  also occur if you see "outfifo1" being incremented on the "Fifo"
  line during TX.  Try increasing the FifoSize.

## Full Duplex Testing with loopback

Settings - Edit Settings - Half Duplex check box

FreeDV GUI can operate in full duplex mode which is useful for
development or listening to your own FreeDV signal as only one PC is
required.  Normal operation is half duplex.

TX and RX signals can be looped back via an analog connection between
the sound cards.

On Linux, using the ALSA loopback module:
```
  $ sudo modprobe snd-aloop
  $ ./freedv

  In Settings > Edit Settings:
    RX Audio > From Radio: Loopback PCM (hw:1,0)
    TX Audio > To Radio:   Loopback PCM (hw:1,1)
```

## Experimental Features

Occasionally there are some features that may be unstable or otherwise not ready to officially be released.
To experiment with these features, you can go to Settings->Edit Settings->Debugging and enable "Enable Experimental
Features". Note that if you have problems after enabling this setting, it is recommended to disable it again to
verify that an experimental feature is not causing trouble. (Additionally, if you're able to confirm that
an experimental feature is causing problems, please file a bug report!)

# Tips

1. The space bar can be used to toggle PTT.
1. Double-click a spectrum or waterfall display to adjust tuning in either RADE mode. The vertical red line on the frequency scale shows the selected tuning frequency, and FreeDV tracks signal drift once it syncs. Middle-click re-centers tuning. These controls remain available in Independent and Notebook workspaces.

# Common Problems

## FreeDV Sets Radio To Wrong Mode

By default, FreeDV attempts to set the radio's mode to DIGU/USB-D. Some radios do not support data modes and only have USB. For these, you can go to Settings->Edit Settings->Rig Control and check the
"Use USB instead of DIGU" option. This will cause FreeDV to use the standard USB mode for rig control instead.

Note that for best results, your radio should have all processing disabled if you're using the standard USB mode. This
disabling of processing typically takes place when using data mode.

## Overdriving Transmit Level

This is a very common problem for first time FreeDV users.  Adjust your transmit levels so the ALC is just being nudged. More power is not better with FreeDV.  An overdriven signal will have poor SNR at the receiver.  

## I can't set up FreeDV, especially the Sound Cards

This can be challenging the first time around:

1. Try a receive only (one audio card) set up first.

1. Ask someone who already runs FreeDV for help.

1. If you don't know anyone local, ask for help on the digital voice
mailing list.  Be specific about the hardware you have and the exact
nature of your problem.

## Hamlib does not work with my Icom radio

The most common issue with Icom radios is that the CI-V address configured
in FreeDV does not match the address configured in the radio. Ensure that
the CI-V address in both FreeDV and on the radio are the same. If "00" is
used on the FreeDV side, ensure that the "CI-V Transceive" option is enabled
on the radio or else the radio will not respond to requests directed to that
address.

On newer radios (e.g. 7300, 7610), you may also need to set "CI-V USB Echo Back" 
to ON as this may be set to OFF by default.

## Hamlib seems not reliable on my Linux machine

Some Linux distributions come with pre-installed software that may try to use
serial ports that your radio creates. You may have problems initialising your radio
or CAT control via hamlib may seem unreliable or time out.

*Brltty* is software that looks on serial ports for a Braille device which will also
upset CAT communication with your radio. Typically this is seen as a timeout error windw
from hamlib.

Stop BRLTTY as follows:

```
sudo systemctl stop brltty-udev.service
sudo systemctl disable brltty.service
sudo systemctl mask brltty-udev.service
```

BRLTTY is the most common cause of communication problems but it's also been reported
that in some cases ModemManager can give trouble.

*ModemManager* is on some Ubuntu based distributions and it will try to reset a modem
by sending AT commands which will upset your radio.

Stop ModemManager as follows:

```
sudo systemctl stop ModemManager
sudo systemctl disable ModemManager
sudo systemctl mask ModemManager
```

## I'm using OmniRig and have problems with rig control

If you're using OmniRig and have problems getting rig control to work, please attempt
to update the INI files for OmniRig. These can be found by going [here](https://dxatlas.com/Download.asp)
and clicking on the "INI files for OmniRig" link. There may also be a newer OmniRig version
available at that same link which could work better if you are running an older version.

## I need help with my radio or rig interface

There are many radios, many computers, and many sound cards.  It is
impossible to test them all. Many radios have intricate menus with
custom settings.  It is unreasonable to expect the authors of FreeDV to
have special knowledge of your exact hardware.

However someone may have worked through the same problem as you.  Ask
on the digital voice mailing list.

## Can't hear anything on receive

Many FreeDV modes will not play any audio if there is no valid signal.
You may also have squelch set too high.  In some modes the **Analog**
button will let you hear the received signal from the SSB radio.

Try the Test Wave Files above to get a feel for what a FreeDV signal
looks and sounds like.

## Hearing myself whenever I transmit

Verify audio device settings in FreeDV. If your audio settings are correct,
there are a few other possibilities:

1. If on Windows, make sure all audio effects are disabled on all devices used with FreeDV.
2. Turn off TX monitoring (right-click on XMIT button and make sure "Monitor transmitted audio" is unchecked).

## The signal is strong but FreeDV won't get sync and decode

Do you have the correct sideband? See USB or LSB section.

Is it a FreeDV signal?  SSTV uses similar frequencies. To understand what FreeDV sounds like, see the Test Wave Files section.

## PTT doesn't work.  It works with Fldigi and other Hamlib applications.

Many people struggle with initial CAT control and PTT setup:

1. Read the "CAT/PTT Configuration" section above.

1. Try the "Test PTT" button inside Settings->Edit Settings->Rig Control.

1. Check your rig serial settings.  Did you change them from defaults
for another program?

1. Linux version: do you have permissions for the serial port?  Are you a member
of the ```dialout``` group?

1. Ask someone who already uses FreeDV to help.

1. Contact the digital voice mailing list.  Be specific about your
hardware, what you have tried, and the exact nature of the problem.

## I'm on Windows and serial port PTT doesn't work with my USB to serial adapter.

Please verify that you are running the correct drivers for the USB to serial adapter
that you're using. Information and download links for the drivers used by the most
common devices can be found [here](https://www.miklor.com/COM/UV_Drivers.php). 

While it is preferred to use devices that use authorized/original versions of the
various USB to serial chipsets, it is possible to use some cloned devices with 
older drivers. When doing this, you may also need to force Windows to use an older 
version of a driver instead of automatically updating the driver on reboot. See
[here](https://wethegeek.com/how-to-disable-automatic-driver-updates-in-windows-10/)
for instructions on doing so in Windows 10. For Windows 8:

1. Search for "Change device" in the Windows 8 Start menu.
1. Click on where it says "Change device installation settings".
1. Select the "No, let me choose what to do" option.
1. Check the "automatically get the device app" option, then click Save changes to save the settings you just chose.

## I installed a new version and FreeDV stopped working

Back up your configuration and shared profile-selection state first. If an explicit
profile is the problem, **Settings > Load Default Configuration** returns to the
existing default settings; it does not erase those settings or reset every key.
Review audio and CAT devices in **Settings > Edit Settings** before starting.

## FreeDV crashes when I press Start

Have you removed/changed USB audio devices? If you remove/change USB audio devices without pressing Settings - Edit Settings, FreeDV may crash.  See Changing Audio Devices above.

## FreeDV can't be opened on macOS because the developer cannot be verified

From January 2020 Apple is enforcing notarization for all macOS applications. While official releases of FreeDV are signed,
other types of builds may not be. This may result in a dialog box similar to the below:

![Notarization Error](contrib/osx_notarization1.png)

(or on later releases of macOS) a message indicating that the FreeDV binary is "corrupt". To override the notarization requirement
and execute FreeDV, run the following from Terminal:

```
xattr -d com.apple.quarantine FreeDV.app
```
or
```
xattr -d -r com.apple.quarantine FreeDV.app
```

## I'm on a Mac and my preferred audio device isn't appearing

macOS has a longstanding issue that prevents certain audio devices from appearing. More info [here](http://www.w1hkj.com/files/fldigi/AppleAudioCodec.html).

## FreeDV doesn't preserve window positions on Linux

Many Linux distributions are switching away from X11 and towards a new GUI system known as Wayland.
Wayland explicitly does not support window positioning by applications, instead leaving it to the user's
compositor to control window positioning. You can force use of X11 via the Xwayland compatibility layer
by adding `GDK_BACKEND=x11` to your environment to regain the ability to preserve window positioning
if desired.

# Converting this document to PDF

Use the existing Pandoc/LaTeX process from the repository root, with the final
reviewed release source checked out. The PDF title records the source commit
and generation date; generate HTML and PDF from the same Markdown snapshot.
The short commit hash avoids presenting a nearest historical tag as the current
manual identity. During preparation the title is explicitly unreleased. These
commands retain the Pandoc/LaTeX rendering options in
`.github/workflows/update_freedv_manual.yml`:

```sh
git_hash=$(git rev-parse --short HEAD)
manual_date=$(date "+%b %d %Y")
manual_title="FreeDV User Manual 3.0.0-W2MWS.27 (Unreleased)"
pandoc USER_MANUAL.md -o USER_MANUAL.pdf -fmarkdown-implicit_figures \
  --from=markdown -V geometry:margin=1in --toc --highlight-style=espresso \
  --number-sections \
  -V title:"${manual_title}\linebreak ${manual_date} ${git_hash}" \
  -H disable_float.tex
pandoc -o USER_MANUAL.html -fmarkdown-implicit_figures --from=markdown \
  --number-sections USER_MANUAL.md
```

Pandoc, a working LaTeX PDF engine and its required packages must already be
available. Keep `disable_float.tex`, linked images and the recorded Pandoc/LaTeX
versions with the generation environment. Do not reuse a PDF from an earlier
release. The workflow also contains commit/push steps; those are separate from
local document generation and are not needed to render these files.

# Glossary

Term | Notes
------- | ---------------------------------------------------------------------------------------------
AWGN | Additive White Gaussian Noise - a channel with just noise and no fading (like VHF)
FEC | Forward Error Correction - extra bits to we send to protect the speech codec bits
LDPC | Low Density Parity Check Codes - a family of powerful FEC codes

# Release Notes

## W2MWS .27 (Unreleased)

Target tag: `v3.0.0-W2MWS.27`. Application version: `3.0.0-W2MWS.27`.
Upstream source integration includes `1911b978` and the FreeDV 3.0.0 release.
This is source preparation, not a claim of completed .27 runtime qualification.

* Adopt production versioning without changing FreeDV W2MWS installation,
  executable, bundle identifier or configuration locations. RADEV1 remains the
  default; valid saved V1/V2 selections persist and modes change only while stopped.
* Adopt backend and RADE 2.0.0. Both modes use official backend voice pipelines;
  a separately namespaced legacy codec retains V1 eight-character EOO callsigns,
  and V2 uses official streamed text processing and synchronization handling.
  V2 supports compound callsigns of up to 32 characters. The waveforms are not
  interoperable over the air; new/old peer compatibility still requires testing.
* Reuse the connected controller for Settings Test PTT while receiving, instead
  of opening another connection to an owned radio/port. Require saved PTT
  settings and refuse testing during transmission. Retain cancellation,
  ownership and existing CAT/QSY, sideband, restoration and TX safeguards.
* Scroll Settings pages when necessary, and avoid complete Reporter column
  refits for highlight-only updates. Preserve themes, HiDPI, Watchlist actions,
  Independent/Notebook workspaces and saved window geometry.
* Retain independent Reporter settings, both defaulting to `qso.freedv.org`,
  and active-mode session identity. Preserve recording, playback and voice keyer.
* Retain the permanent discontinuation of Decoded Speech. The earlier 96% CPU
  result concerns transcription removal, not a new .27 performance measurement.
* Use Native-validator-v5 for the new dependency/patch profile and production
  tags. Preserve historical .26/v4 evidence, dual-mode Windows/Linux CI,
  automatic native build/resume, explicit human runtime attestation and
  validation, approval-gated staging/dispatch and draft-only release assembly.

No fixes are asserted for outstanding hardware-specific shutdown, USB audio,
Hamlib protocol or missing macOS SNR-axis-label reports. Native platform,
sanitizer, packaging and both-waveform runtime verification remain required.
There is no automatic frequency migration or new center-frequency display.

## W2MWS Stable .26 (Published historical release)

Release tag: `v3.0-dev-W2MWS.26`. Application version: `3.0.0-dev-W2MWS.26`.
W2MWS.26 is published. The following entries preserve its source-preparation
notes and the qualifications recorded at that time; they do not describe .27
validation results.
Upstream source integration now includes `v3.0-dev` through `9980439b`,
following the previous `22155a3c` integration.

### User-facing changes

* Consolidate stable and experimental development into one stable W2MWS product
  supporting both RADEV1 and RADEV2. RADEV1 remains the fresh/missing/invalid
  configuration default; existing valid selections persist. Change waveform
  while stopped; the two waveforms are not interoperable over the air.
* Retain the stable application, Windows installer and configuration identities.
  The separate experimental Windows installation is not automatically removed.
  Existing shared settings and explicit profiles are retained; close other copies
  and back up configuration plus profile-selection state before upgrading.
* Retain independent Reporter settings, both defaulting to `qso.freedv.org`.
  Only the exact former RADEV2 default is migrated; custom and blank values stay.
* Preserve sideband-aware CAT/QSY, TX safeguards, workspaces, themes, Watchlist,
  recording, playback, voice keyer and native RADE text/callsign functionality.
  Decoded Speech transcription remains permanently discontinued.
* Retire the dedicated experimental release stream for future releases. Historical
  tags and notes below retain their original product and waveform context.

* Separate forced RX-only Reporter advertising from physical TX capability,
  correct blank-message sorting, and retain frequency-box units across focused
  edits and Settings Apply/Cancel. (Upstream PR #1704, #1706, #1707)
* With Hamlib handshake explicitly None or XONXOFF, request RTS off unless
  forced on or used for same-port RTS PTT. This is not a confirmed correction
  for the reported Ten-Tec Eagle shutdown or USB audio errors. (PR #1705)

* Remove obsolete default microphone/speaker probes from configured-device
  validation. Setup Wizard default suggestions and explicit selections remain.
* Log and skip Windows endpoint-local discovery failures, while retaining clear
  errors for required devices and global audio failures. Report a validation
  failure once with available backend details. These changes do not establish
  a fix for Ron's particular WASAPI error or shutdown.
* Add offline, themed Release Notes with per-release acknowledgment and manual
  Help-menu access, beginning with W2MWS.26.

### Developer and release infrastructure

* Consolidate dual-mode Windows/Linux CI and verification, retaining numerical
  acceptance policies. These paths must pass for the fixed release candidate;
  their existence is not a claim that this candidate has passed.
* Use a single unified release assembler and reusable native macOS validator v4,
  with local universal macOS builds by default and manual hosted builds optional.
  Candidate source identity remains distinct from assembler execution identity.
* Require validated artifacts, checksums, provenance and an existing unpublished
  draft. Publication remains a separate manual action. See the repository's
  developer release instructions for the full contract.

No new performance measurement, interoperability result or outstanding
runtime-defect resolution is asserted here. In particular, this preparation does
not establish fixes for reported shutdown, audio/USB, CAT protocol or missing
macOS SNR-label issues. Installer upgrades and both-mode runtime checks remain
required before release.

The following entries are historical. Statements about stable-only RADEV1 or a
separate experimental client describe those releases, not the unified client.

## W2MWS Stable .25

Release tag: `v3.0-dev-W2MWS.25`. Application version: `3.0.0-dev-W2MWS.25`.
Upstream integration baseline: `v3.0-dev` through `22155a3c`, integrated at
W2MWS stable commit `3196e355`.

* Integrate checked modem initialization and shutdown/lifetime safety changes.
  Failed initialization leaves the modem stopped and permits retry; statistics
  and FFT storage outlive a modem session, frame-size queries use cached atomic
  dimensions, and callsign handoff is serialized with startup and cleanup.
  Session resources are released after processing workers stop.
* Use the public RADE speech encoder/decoder API for normal RADEV1 digital voice,
  replacing private LPCNet/FARGAN headers and GUI-side architecture selection.
  Decoder initialization and silence priming belong to the public API. This is
  not speech-to-text transcription. Stable remains RADEV1-only; the shared
  dependency's RADEV2 capability does not enable RADEV2 in this application.
* Align the fixed dependency set: freedv-backend
  `b574f82b62d8e09a4213b9e83ee65ccc76b2b273`, RADE
  `28d4483acf7e4926a198b55d4efe1727d1b8dec5`,\
  RNNoise
  `fc853c0d8520e7d27d3c4347cd599eb4cc0f4387`, and Opus 1.6.1.
  The Opus release archive SHA256 is:

  ```text
  6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1
  ```

  Required public speech, pipeline-independent EOO sizing, Reporter sideband,
  QSY and refusal APIs remain checked; the obsolete refusal backport is retired.
* Add Hamlib Serial Handshake selection in Settings and Setup Wizard, including
  WSJT-X-family import. "Default" preserves Hamlib's existing choice for the
  radio; existing configurations receive no forced handshake change.
* Improve application of transmit timeout settings while operating, retaining
  the existing TX termination, EOO and drain paths. Preserve partial FIFO reads,
  silence padding, post-EOO VOX suppression, drain deadlines and TX reentry guards.
* Integrate audio and controller lifetime improvements: Windows COM ownership
  and WASAPI valid-bit handling, CoreAudio buffer allocation, PortAudio device
  initialization, OmniRig COM/lifetime handling, Test PTT cleanup and oversized
  audio-buffer protections. Callback lifetime gates supplement existing
  controller checks. Independent Hamlib readback/command notification handling
  and rejection of obsolete-controller errors remain intact.
* Improve Linux installation and distribution dependency handling, including
  versioned librade shared libraries, symlinks, runtime search paths and standard
  documentation placement. Bundled dependencies remain the release default;
  compatible installed-backend/dependency options serve distribution packagers.
* Preserve `/Reporting/FrequencyList`, existing default and user-defined dial
  frequencies and stored reporting frequency. The upstream automatic 3 kHz
  migration is deliberately excluded. Locale-independent parsing and literal
  configuration reads remain; saved dial frequencies are not shifted.
* Retain RADEV1 native text/callsigns, Independent and Notebook workspaces,
  themes, Reporter, Callsign Watchlist, sideband-aware QSY, CAT/PTT safeguards,
  frequency restoration, recording/playback and voice keyer. Decoded Speech
  remains permanently discontinued. The approximately 96% CPU reduction is the
  earlier controlled Windows RADEV1 transcription-removal benchmark, not a new
  .25 measurement or a modem sensitivity figure.
* Preserve automatic Windows/Linux CI, local universal macOS builds and
  validation, optional manual hosted macOS builds, and existing release assembly
  integrity/provenance checks. This preparation does not create a tag or release.

These changes have not been built or runtime-validated during release
preparation. They do not establish fixes for reported modem shutdown crashes,
USB audio errors, COM6 errors, the underlying intermittent Hamlib protocol error
or missing macOS SNR axis labels. No new measured performance improvement is
claimed. The retained Cocoa correction also requires validation in the new
release build; the earlier .24 notes below describe that release's status.

## W2MWS Stable .24

Release tag: `v3.0-dev-W2MWS.24`. Application version: `3.0.0-dev-W2MWS.24`.
Upstream integration baseline: `v3.0-dev` through `7f6b05a4`.

* Upgrade wxWidgets from 3.3.4 to 3.4.0 (upstream PR #1691), retaining the
  existing W2MWS dependency patches.
* Add a Cocoa static-box geometry correction addressing controls moving upward
  and disappearing in Independent Workspace. Native size measurement is retained,
  with subtree geometry restored afterward. Runtime validation of this correction
  remains outstanding.
* Describe Hamlib errors as "Hamlib radio control error:" while preserving their
  underlying details. Readback notifications are independent of connection and
  command notifications: one failed retrieval is tolerated, consecutive failures
  notify once per outage, and only complete mode-and-frequency retrieval re-arms
  readback notification. Queued errors from obsolete controllers are rejected;
  current-controller startup errors remain eligible for display. The underlying
  intermittent radio protocol failure has not been diagnosed or resolved.
* Incorporate the upstream first-frequency-update initialization fix (PR #1683,
  thanks @sq9fk!), initializing the connection-update flag to false.
* Retain RADEV1 operation, native RADE text/callsigns, Independent and Notebook
  workspaces, themes, Reporter, Callsign Watchlist and existing radio/TX safeguards.
  Decoded Speech transcription remains permanently discontinued as described above.

The reported missing SNR plot axis labels on macOS are not claimed fixed by this
release. No new measured performance improvement is claimed for these changes.

## W2MWS RADEV2 Experimental .15

Release tag: `v3.0-dev-W2MWS-radev2.15`. Application version: `3.0.0-dev-W2MWS-radev2.15`.
Upstream integration baseline: `v3.0-dev` through `22155a3c`, integrated through
W2MWS stable `3196e355` and experimental merge `11f2c71c`.

* Integrate checked modem initialization and shutdown/lifetime safety changes in
  both modes. Failed initialization leaves the modem stopped and permits retry;
  statistics and FFT storage outlive a modem session, frame-size queries use
  cached atomic dimensions, and callsign handoff is serialized with startup and
  cleanup. Session resources are released after processing workers stop.
* Use the public RADE speech encoder/decoder API for RADEV1 and RADEV2, replacing
  private LPCNet/FARGAN headers and GUI-side architecture selection. This is
  normal digital voice processing, not speech-to-text transcription. Retain
  mode-specific frames, RADEV2 feature expansion and recording, RX gap/reset
  behavior, narrowband handling and the separate warmup modem.
* Align the fixed dependency set with stable:\
  freedv-backend `b574f82b62d8e09a4213b9e83ee65ccc76b2b273`,\
  RADE `28d4483acf7e4926a198b55d4efe1727d1b8dec5`,\
  RNNoise `fc853c0d8520e7d27d3c4347cd599eb4cc0f4387`, and Opus 1.6.1.
  The Opus release archive SHA256 is:

  ```text
  6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1
  ```

  The backend's RADE pin is authoritative; the previous GUI pin-rewriting
  mechanism and obsolete Reporter refusal backport are retired. Required public
  speech, EOO sizing, Reporter sideband, QSY and refusal APIs remain checked.
* Add Hamlib Serial Handshake selection in Settings and Setup Wizard, including
  WSJT-X-family import. "Default" preserves Hamlib's existing choice for the
  radio; existing configurations receive no forced handshake change.
* Improve application of transmit timeout settings while operating, retaining
  the existing TX termination, EOO and drain paths. Preserve partial FIFO reads,
  silence padding, post-EOO VOX suppression, drain deadlines and TX reentry guards.
* Integrate audio and controller lifetime improvements: Windows COM ownership
  and WASAPI valid-bit handling, CoreAudio buffer allocation, PortAudio device
  initialization, OmniRig COM/lifetime handling, Test PTT cleanup and oversized
  audio-buffer protections. Callback lifetime gates supplement existing stale
  controller and session checks; independent Hamlib readback/command notification
  handling and uncached confirmed-mode readback remain intact.
* Improve Linux installation and distribution dependency handling, including
  versioned librade shared libraries, symlinks, runtime search paths and standard
  documentation placement. Bundled dependencies remain the release default;
  compatible installed-backend/dependency options serve distribution packagers.
* Preserve both selectable modes, RADEV1 as default, selection while stopped and
  persistence across sessions, independent Reporter hostname settings and RADEV2
  compound callsigns/data symbols. RADEV1 EOO callsign limits and the modes'
  over-the-air incompatibility remain. Sideband selection, delayed QSY, DIG-L
  fallback, frequency-only restoration and TX safeguards are retained.
* Default both modes to the production Reporter server, `qso.freedv.org`, as
  confirmed by K6AQ for the official RADE V2 release. Automatically migrate and
  persist the former RADEV2 default while preserving other custom hostnames and
  independent mode settings. Existing session replacement retains each active
  mode's Reporter identity even when both hostname settings match.
* Preserve `/Reporting/FrequencyList`, existing default and user-defined dial
  frequencies and stored reporting frequency. The upstream automatic 3 kHz
  migration is deliberately excluded; neither mode shifts saved frequencies.
  Locale-independent parsing and literal configuration reads remain.
* Retain Independent and Notebook workspaces, themes, Reporter, Callsign
  Watchlist, native RADE text/callsigns, recording/playback and voice keyer.
  Decoded Speech remains permanently discontinued. The approximately 96% CPU
  reduction is the earlier controlled Windows RADEV1 transcription-removal
  benchmark, not a new .15 measurement or a modem sensitivity figure.
* Preserve automatic Windows/Linux CI, local universal macOS builds and
  validation, optional manual hosted macOS builds, and existing release assembly
  integrity/provenance checks. This preparation does not create a tag or release.

These changes have not been built or runtime-validated during release
preparation. They do not establish fixes for reported modem shutdown crashes,
USB audio errors, COM6 errors, the underlying intermittent Hamlib protocol error
or missing macOS SNR axis labels. No new measured performance improvement is
claimed. The retained Cocoa correction also requires validation in the new
release build; the earlier .14 notes below describe that release's status.

## W2MWS RADEV2 Experimental .14

Release tag: `v3.0-dev-W2MWS-radev2.14`. Application version: `3.0.0-dev-W2MWS-radev2.14`.
Upstream integration baseline: `v3.0-dev` through `7f6b05a4`.

* Upgrade wxWidgets from 3.3.4 to 3.4.0 (upstream PR #1691), retaining the
  existing W2MWS dependency patches.
* Add a Cocoa static-box geometry correction addressing controls moving upward
  and disappearing in Independent Workspace. Native size measurement is retained,
  with subtree geometry restored afterward. Runtime validation of this correction
  remains outstanding.
* Describe Hamlib errors as "Hamlib radio control error:" while preserving their
  underlying details. Readback notifications are independent of connection and
  command notifications: one failed retrieval is tolerated, consecutive failures
  notify once per outage, and only complete mode-and-frequency retrieval re-arms
  readback notification. Queued errors from obsolete controllers are rejected;
  current-controller startup errors remain eligible for display. The underlying
  intermittent radio protocol failure has not been diagnosed or resolved.
* Incorporate the upstream first-frequency-update initialization fix (PR #1683,
  thanks @sq9fk!), initializing the connection-update flag to false.
* Retain both RADEV1 and RADEV2, selection while stopped and persistence across
  sessions, separate configurable Reporter servers, and RADEV2 compound callsigns.
  The modes remain incompatible over the air. Mode-specific performance figures
  and RADEV1 callsign limitations are unchanged.
* Retain sideband selection, DIG-L fallback, delayed QSY, confirmed CAT readback,
  frequency-only restoration, TX drain/EOO/VOX safeguards, and stale-session checks.
* Retain native RADE text/callsigns, Independent and Notebook workspaces, themes,
  Reporter and Callsign Watchlist.
  Decoded Speech transcription remains permanently discontinued as described above.

The reported missing SNR plot axis labels on macOS are not claimed fixed by this
release. No new measured performance improvement is claimed for these changes.

## Upstream V3.0.0 (2026)

The following entries retain upstream history and attribution. This W2MWS
implementation retains RADEV1 alongside RADEV2; statements
about upstream mode changes do not remove either W2MWS mode.

1. Enhancements:
    * Upstream RADEV2: Standardize mode as USB (W2MWS retains sideband selection). (PR #1397, #1454, #1654) - thanks @barjac!
    * Combine all configuration into Settings->Edit Settings. (PR #1418, #1511)
    * Rework Easy Setup window into new Setup Wizard. (PR #1418, #1432, #1513)
    * Add ability to record both the raw and decoded RX audio. (PR #1501)
    * Linux/PulseAudio: Show friendlier device names in configuration windows. (PR #1508)
    * Add ability to import configuration from WSJT-X/WS/JTDX/JS8Call. (PR #1513, #1539)
    * Add dark mode support for Windows. (PR #1518, #1529, #1560)
    * Add infrastructure for translating FreeDV into other languages. (PR #1526)
    * Hamlib: only allow selecting a PTT serial device when using RTS or DTR for PTT. (PR #1544)
    * Improved ease of use when adjusting predefined frequencies. (PR #1570, #1581) - thanks @barjac!
    * Improved Level metering and AGC for easier input level adjustment. (PR #1532, #1599, #1604) - thanks @barjac!
    * Hamlib/OmniRig: add option to disable saving and restoring the radio's frequency on start and stop. (PR #1600)
    * RADE: fill in the missing high frequencies when transmitting with an 8 kHz mic (e.g. a Bluetooth headset). (PR #1614)
    * Settings: apply half duplex and the VOX tone immediately while running, allow changing the PTT key and TX/RX delay, and note which settings take effect the next time FreeDV starts. (PR #1631)
    * Settings: apply every setting while running, restarting the audio or reconnecting to the radio and reporting services as needed, once back on receive. (PR #1632, #1649, #1690) - thanks @barjac!
    * FreeDV Reporter: report which sideband (USB or LSB) the radio is on, and show other stations' after their frequencies. (PR #1644)
    * Spectrum and Waterfall: show ">>>" or "<<<" beside the tuning line when a received RADEV2 signal is too far off the frequency FreeDV is tuned to. (PR #1664; in W2MWS these indicators apply only to RADEV2.)
    * Reporting: take callsigns of up to 32 characters, including prefixes and suffixes, which RADEV2 carries. (Longer callsigns take longer to appear to other stations.) (PR #1664)
2. Bugfixes:
    * Fix silence being mixed into the first half second of each transmission, and holes in the signal at its start. (PR #1562)
    * Hamlib/OmniRig: fix the radio sometimes being put back on FreeDV's frequency after being tuned elsewhere just after Start. (PR #1632)
    * Settings: recognise a frequency that's already in the Predefined Frequencies list however it's typed (e.g. 10.136 for 10.1360), so that it isn't added a second time and can be removed. (PR #1646)
    * Settings and Setup Wizard: with reporting on, require a callsign and a valid grid square/locator before saving, and show a grid square that isn't one in red. The Setup Wizard says when a grid square imported from another program isn't one, instead of importing it. (PR #1655, #1659)
    * Settings: let a frequency too small to show, saved by an earlier version, be removed from the list. (PR #1660)
    * Settings and Setup Wizard: with reporting on, require a callsign FreeDV Reporter accepts, and show one it won't in red. The Setup Wizard says when a callsign imported from another program isn't one, instead of importing it. (PR #1670, #1672)
    * Various memory safety improvements. (PR #1687)
    * Hamlib: with Serial Handshake set to None or XONXOFF, turn RTS off so that radios which take it as PTT don't transmit. (PR #1705)
    * FreeDV Reporter: "Force RX Only reporting" no longer stops FreeDV from transmitting (including with the PTT key); it only keeps transmissions off FreeDV Reporter. (PR #1704)
    * FreeDV Reporter: fix a crash when the list is sorted by Msg and two or more stations have no message. (PR #1706)
    * Fix race condition involving frequency unit changes. (PR #1707)
3. Build system:
    * Update wxWidgets to 3.4.0. (PR #1560, #1556, #1691)
    * CI: only build with PGO, run the tests and report coverage on merges; other pushes get unsigned packages to try out. (PR #1563, #1585)
    * Various packaging improvements. (PR #1695, #1696, #1697)
4. Other:
    * Remove legacy FreeDV modes (700D/700E/1600). (PR #1407, #1411, #1415)
    * Add automated tests of the user interface: Setup Wizard, FreeDV Reporter, Settings, main, Log QSO, Start Recording and Filter windows, plots, audio device errors, serial port PTT and rig control. (PR #1544, #1546, #1548, #1550, #1551, #1553, #1554, #1556, #1588, #1595)
    * Run the automated user interface tests, and report test coverage, as part of CI. (PR #1556)
    * Run the automated user interface tests on macOS. (PR #1563)
    * Run the automated user interface tests on Windows. (PR #1566, #1607)
    * Remove unused plot, main window and FreeDV Reporter code. (PR #1556)
    * Settings: play back audio input tests through the speaker/headphones instead of the radio. (PR #1548)
    * Add tests of whole transmissions through the TX/RX threads without sound cards, and diagnostics for rade_loss test failures. (PR #1562)
    * Add translations for Swedish, Brazilian Portuguese and Latvian. (PR #1615)
    * Additional data race cleanup. (PR #1616)
    * Settings: remove the txRxThreadPriority, txRxDumpTiming and APiVerbose debugging options, which had no effect. (PR #1632)
    * Add tests of audio device and engine thread safety, re-recording a voice keyer message, and Settings' Test PTT. (PR #1625)
    * Add new FreeDV application icon. (PR #1641)
    * Add tests covering more of FreeDV Reporter, Settings, the Setup Wizard, the main window and the configuration code, and remove unused plot and main window code. (PR #1646)
    * Upstream removed RADEV1 in favour of RADEV2. (PR #1664) W2MWS retains both RADEV1 and RADEV2, selectable while stopped.

*Upstream history: Legacy FreeDV modes (700D/700E/1600) were removed due to low use; upstream also removed RADEV1 in favour of RADEV2. The unified W2MWS client retains RADEV1 alongside RADEV2. FreeDV 2.4.x remains available for the older 700D/700E/1600 modes.*

## V2.4.2 TBD 2026

1. Bugfixes:
    * FreeDV Reporter: don't select the station under the mouse when the list gains focus without a click. (PR #1611)
    * Fix waterfall going black when the received audio level is very low. (PR #1618)
    * Windows: stop busy-waiting in the audio threads, which increased CPU usage in 2.4.1. (PR #1617)
    * Let the radio's audio finish before releasing PTT in modes other than RADE, and don't play what's left into the radio after it returns to receive. (PR #1622)
    * Fix various audio thread races and teardown gaps. (PR #1620)
    * Send WSJT-X's Logged ADIF message when a QSO is logged, so that logging programs which save contacts from it (e.g. Log4OM) log FreeDV contacts automatically. (PR #1624)
    * Fix memory corruption in the waterfall after a mode change, and in the RF spectrum with large audio blocks. (PR #1626)
    * Fix races between audio engine error reports and FreeDV starting, stopping or exiting. (PR #1626)
    * Fix a voice keyer recording being left unreadable when a new one is started before it's stopped, or corrupted when the new one is to the same file. (PR #1626)
    * Fix the PTT dialog's Test button leaving a radio connection running after each test. (PR #1626)
    * Cover a briefly late microphone with silence rather than leaving a gap in the transmitted signal. (PR #1621)
    * Fix intermittent dropouts drawn in the Frm Radio, Frm Mic and Frm Decoder plots, and their traces falling behind the audio. (PR #1628)
    * Hamlib: fix rigctld sometimes dropping FreeDV's connection when Test PTT is clicked again, Start follows Stop quickly, or another program disconnects from rigctld, just as FreeDV connects. (PR #1634)
    * Fix Test PTT becoming usable again before the radio was unkeyed and the serial port closed, when using serial port or OmniRig PTT. (PR #1636)
    * Stop the play file and any recording when the modem stops. (PR #1642)
    * Refuse what isn't a number instead of saving stack garbage. (PR #1643, #1648)
    * FreeDV Reporter (macOS): leave no station selected when the selected one's row is hidden by a filter or removed, rather than selecting the station below it. (PR #1647)
    * FreeDV Reporter: fix a crash when the server reports a station that's already connected. (PR #1645)
    * Linux: warn when the sound server moves FreeDV's audio to another device. (PR #1652)
    * Keep windows where they were left on displays above or to the left of the main one, or further right than 2048 pixels, while still bringing back any that are no longer on a display. (PR #1650)
    * Settings: refuse a grid square that isn't one. (PR #1656)
    * Easy Setup and Audio Options: refuse a grid square or sample rate that isn't one, keeping the value the box was given; a device listing no sample rates uses its own default, and the audio Test buttons use the rate of the device being tested. (PR #1657)
    * Audio Config: fix a crash when the GUI is slow to draw a Test button's plot. (PR #1680) - thanks @sq9fk!
    * Settings: don't list a frequency too small to show. (PR #1660)
    * Rig control: bounds-check the Hamlib model list, and make a second serial connect a no-op. (PR #1661)
    * Fix PTT input, Reporter queue and Time-Out Timer callbacks that outlive their objects. (PR #1668)
    * Reporting: refuse a callsign that FreeDV Reporter won't accept, and when its server refuses the one FreeDV has, say so and show the other stations instead of an empty list. Received callsigns are only reported when the whole text is one. (PR #1670)
    * OmniRig: don't sometimes ignore the radio's first frequency report after connecting. (PR #1683) - thanks @sq9fk!
    * Play the end of the EOO instead of discarding it when it doesn't fill a whole sound card buffer. (PR #1686) - thanks @sq9fk!
2. Documentation:
    * User manual: Update reference to Experimental Features section. (PR #1613)
    * User manual: Explain why the sound server can move FreeDV's audio on Linux, and the audio problems caused by several USB audio devices sharing a hub. (PR #1652)
3. Build system:
    * Build the macOS DMG as ULFO. (PR #1639)
    * Match log message formats to their arguments, so that FreeDV builds when freedv-backend checks them. (PR #1682)

## V2.4.1 October 2026

1. Bugfixes:
    * Add logic to prevent FIFO sizes that are too small to allow TX thread to function. (PR #1474)
    * Fix RX/TX level-meter gauge contamination. (PR #1475) - thanks @barjac!
    * Fix Hamlib-related build failure with Hamlib 5.0~git. (PR #1477)
    * macOS: Fix dyld error on startup when enabling sanitizers in build. (PR #1478)
    * Fix potential equalizer bug that could introduce corrupted audio. (PR #1480)
    * Fix uninitialized value read during waterfall plot render. (PR #1481)
    * Match std::atomic memory ordering to what each atomic actually synchronises. (PR #1482)
    * Remove use of mutexes in audio path during callsign decode. (PR #1486, #1493)
    * Tighten audio thread timings on macOS and Windows. (PR #1494)
    * Harden audio FIFO handling and WASAPI stop timing. (PR #1496)
    * Fix crash when testing Easy Setup with an invalid audio configuration. (PR #1500)
    * Various data race cleanups. (PR #1502)
    * Avoid page cache miss on startup when loading RADE. (PR #1506)
    * Stop playback of RX file before TX start. (PR #1507)
    * Fix horizontal lines in waterfall on HiDPI/fractionally scaled Linux displays. (PR #1514)
    * Reduce GUI thread paint and FreeDV Reporter overhead. (PR #1515, #1530)
    * PulseAudio: give each device its own connection. (PR #1523)
    * Fix possible deadlock on playback completion. (PR #1533)
    * Windows: add logic to detect audio device stalls. (PR #1537)
    * Keep RX muted after TX until the radio confirms PTT off. (PR #1536, #1602, #1603, #1605)
    * Fix FreeDV hanging when starting the Voice Keyer with a cloud-backed file. (PR #1534)
    * Fix data races on settings read by the audio threads. (PR #1535)
    * Prevent a closed network connection from terminating FreeDV with SIGPIPE. (PR #1540)
    * Fix equalizer bass/treble filters being designed for the wrong sample rate. (PR #1542)
    * Fix frequency list entries occasionally being saved 1 Hz low. (PR #1542)
    * Fix text settings containing e.g. "$HOME" being altered when loaded. (PR #1542)
    * Hamlib/OmniRig: fix frequency/mode requested prior to connecting not being applied. (PR #1542)
    * Reject stereo files in "Play File - From Radio" instead of playing them at half speed. (PR #1542)
    * Fix possible crashes when stopping while using a serial port for PTT input. (PR #1542)
    * Hamlib: fix limit on time spent waiting for the radio not always being applied. (PR #1542)
    * FreeDV Reporter: fix incorrect distances/headings when one's own grid square is incomplete. (PR #1542)
    * FreeDV Reporter: fix stations sorting in the wrong order when their frequencies are more than about 2.1 GHz apart. (PR #1558)
    * Fix crash when closing FreeDV right after stopping with a radio connected. (PR #1543)
    * FreeDV Reporter: fix idle filter menu check marks after cancelling a custom idle time. (PR #1547)
    * FreeDV Reporter: disable Request QSY once a request has been sent. (PR #1547)
    * Voice keyer: fix button not showing "Stop Voice Keyer" while the voice keyer is running. (PR #1549)
    * Voice keyer: fix newly recorded file being forgotten the next time FreeDV starts. (PR #1549)
    * Fix Load Default Configuration reloading the configuration in use instead of the default one. (PR #1549)
    * Linux: fix Load Default Configuration loading an empty configuration rather than the default one. (PR #1557)
    * Logging: fix logged contacts sometimes being timed a second early. (PR #1552)
    * Fix FreeDV being unable to exit after pressing Start with a sound device that couldn't be opened. (PR #1559)
    * Fix possible crash when an audio device fails to open before FreeDV has asked to be told of its errors. (PR #1559)
    * Linux: fix audio pausing for up to two more seconds after FreeDV's audio processing has been held up for more than two. (PR #1559)
    * Settings: fix a typed-in frequency losing its last three digits when switching from kHz to MHz and pressing Apply. (PR #1559)
    * Linux: fix crash on pressing Start with no sound server (PipeWire/PulseAudio) running. (PR #1555)
    * Linux: report losing the sound server while running, and fix Stop getting stuck afterwards. (PR #1555)
    * Fix each use of Adjust Monitor Volume leaving a hidden popup behind. (PR #1555)
    * Filter: fix equaliser changes being ignored if the window was opened before pressing Start. (PR #1552)
    * Fix each use of Log QSO leaving a hidden window behind. (PR #1552)
    * Recording: restrict a pasted recording suffix to the same characters as a typed one. (PR #1552)
    * FreeDV Reporter: fix a direction of 0 being shown for stations without a usable grid square after changing the band filter. (PR #1564)
    * macOS: fix the last block of audio being sent to the radio over and over after transmitting, rather than silence. (PR #1564)
    * Fix a saved main window size too small to be of use being kept. (PR #1564)
    * Rig control: fix FreeDV briefly going back to the previous frequency after changing it (and so e.g. choosing the wrong sideband for analog mode when switched to straight after changing band). (PR #1564)
    * macOS/Windows: fix possible crash or garbled log output when some audio device and thread errors are logged. (PR #1564)
    * Windows: fix the main window being too small to show the waterfall and spectrum the first time FreeDV is started on a high DPI display. (PR #1565)
    * Windows: fix FreeDV Reporter not removing what's left of a flag from the status message after part of it is deleted. (PR #1565)
    * Fix a possible crash when FreeDV is asked to exit again while it's exiting with the FreeDV Reporter window open. (PR #1565)
    * Fix Test PTT sometimes staying greyed out after a radio or serial port that couldn't be opened. (PR #1565)
    * Fix silence being mixed into the first half second of each transmission. (PR #1567, #1568)
    * Fix the voice keyer's RX pause and wait for a reply, the slow SNR display and the statistics reset after losing sync running twice as fast as intended. (PR #1571)
    * Fix the spectrum plot's sync tuning line being drawn using an uninitialized value until the plot's first update. (PR #1572)
    * FreeDV Reporter: fix stations that connected or transmitted within the same second sorting in a random order. (PR #1573)
    * Fix a data race on whether FreeDV is running, between the window and the thread that starts and stops it. (PR #1575)
    * Fix data races between the window, audio and processing threads on squelch, resync count, sound card count, PortAudio counters, debug switches, recording state and EQ filter re-apply flags. (PR #1578)
    * Fix data races on the transmit mode selection when changed while FreeDV is running, and on the queue holding received text characters. (PR #1578)
    * Linux: Fix Options frequency list scrollbar on first open. (PR #1579)
    * Fix data races between the window and the threads that start/stop FreeDV and process audio on the frequency offset display, the list of active reporters and the audio device latency check at the end of TX. (PR #1583)
    * macOS: fix a possible crash when an audio device that failed to start, or was already stopped, is stopped again. (PR #1583)
    * Windows: fix audio devices closing their timing handles while the audio processing thread could still be waiting on them, and undoing the 1 ms timer resolution request twice. (PR #1583)
    * Prevent duplicate contacts from being restored. (PR #1589)
    * Disable Log QSO button if logging is disabled. (PR #1589)
    * Keep a typed FreeDV Reporter status message when the saved list closes. (PR #1590)
    * Stop the radio recording budget at zero instead of wrapping it. (PR #1592)
    * Windows: Fix issue preventing audio devices that don't support raw mode from starting. (PR #1594)
    * PlotScalar: draw the trace when the plot is wider than its sample count. (PR #1597) - thanks @barjac!
    * Linux/FreeDV Reporter: fix uninitialized value deciding whether a selection is honored. (PR #1606)
    * Allow microphone and speaker devices below 16 kHz (such as Bluetooth headsets in call mode) with a warning instead of refusing to start. (PR #1608)
    * FreeDV Reporter: fix possible crash when repeatedly connecting and disconnecting. (freedv-backend PR #44)
    * FreeDV Reporter: fix exiting FreeDV taking up to 60 seconds when the server stalls setting up the secure connection; give up on it after 10 seconds instead. (freedv-backend PR #63)
    * FreeDV Reporter: fix memory leak when FreeDV exits just as FreeDV Reporter connects. (freedv-backend PR #75)
    * Recording: fix up to the last 100 ms of audio being lost when a recording stops, and log when audio has to be dropped. (freedv-backend PR #71, #72)
    * Fix conversion of 16-bit audio to floating point going slightly past full scale. (freedv-backend PR #60)
    * Fix buffer overruns when one RADE receive call decodes several frames and when resampling 8 kHz audio by large ratios. (freedv-backend PR #78)
    * Fix the audio pipeline rebuilding its resampler when the sample rate is unchanged but not when it changes, and freeing the kept resampler twice. (freedv-backend PR #78)
    * FreeDV Reporter: refuse a secure connection if TLS 1.2 or certificate hostname checking can't be enforced. (freedv-backend PR #78)
    * macOS/FreeDV Reporter: fix endless loop and log spam when the connection closes while sending. (freedv-backend PR #78)
    * Fix network and threading code continuing after a failed socket or semaphore setup, Linux semaphore waits ending early on a signal, and a macOS crash on an empty background task. (freedv-backend PR #78)
    * Windows: fix exiting FreeDV taking 20 seconds or more while logging heavily. (freedv-backend PR #78)
2. Build system:
    * Windows versions are now built with llvm-mingw 20260908 (PR #1489)
    * Ccache support extended to third party dependencies. (PR #1498, #1505))
    * Fix bundled libsndfile build on lib64 systems and strncpy build error. (PR #1510)
    * Only use system libraries that can actually be linked. (PR #1521)
    * Optimizations to reduce full rebuild time. (PR #1538)
    * Build bundled wxWidgets and LibreSSL optimized and without debugging information, and only use ccache in CI for the builds that compile them. (PR #1561)
    * Add unit tests for non-GUI code. (PR #1542)
    * Add tests of whole transmissions through the TX/RX threads without sound cards. (PR #1567)
    * Resolve build failure on OpenSUSE Tumbleweed. (PR #1577)
    * Fix Windows build failures with newer llvm-mingw (clang/libc++) releases. (freedv-backend PR #51)
    * Fix Windows build with older mingw-w64 headers that don't declare SetThreadDescription. (freedv-backend PR #60)
    * macOS: fix RNNoise build failure with newer Xcode versions. (freedv-backend PR #59)
    * Fix build errors with GCC 16 and with OpenSSL 4 deprecations. (freedv-backend PR #41, #73)
3. Documentation:
    * Update documentation to reflect new repo URL. (PR #1569)
4. Other:
    * Various GUI performance improvements. (PR #1481, #1521, #1524, #1527, #1531)
    * Windows audio thread timing improvements. (PR #1488)
    * Log when the sound server puts a PulseAudio stream on another device. (PR #1591)
    * Log from the audio threads without blocking them. (freedv-backend PR #60)
    * Various packaging improvements. (PR #1693)

## V2.4.0 August 2026

1. Bugfixes:
    * Hamlib: Allow two timeouts during connection process to allow Icom marine radios to behave better. (PR #1369, #1388)
    * Rename sanitizers.h->freedv_sanitizers.h due to name conflicts. (PR #1372)
    * Fix intermittent non-response to short PTT clicks to stop TX. (PR #1375) - thanks @barjac!
    * Revert to libsamplerate library to fix remaining audio quality issues. (PR #1379)
    * Right-justify SNR column in FreeDV Reporter to improve appearance. (PR #1387) - thanks @barjac!
    * Hamlib: Set frequency again on mode changes. (PR #1395)
    * Consolidate EOO length calculation in freedv-backend to improve callsign decode reliability. (PR #1402)
    * Hamlib: Switch off memory channel before setting frequency/mode. (PR #1403) - thanks @barjac!
    * Hamlib/OmniRig: Round received frequency to nearest 100 Hz. (PR #1373)
    * Tighten remaining audio settings to improve audio drops. (PR #1412)
    * Fix corruption of string config arrays containing commas. (PR #1417) - thanks @barjac!
    * Suppress button flicker in Linux light themes. (PR #1419, PR #1421) - thanks @barjac!
    * Only preserve previously selected tab on TX if it's in the same group as 'From Mic'. (PR #1428)
    * Scalar plot label alignment fix for Y axis of Frm Decoder/Mic/Radio, SNR and Spectrum plots. (PR #1429) - thanks @barjac!
    * Fix window position restore under KWin and labwc (main window + FreeDV Reporter window). (PR #1431, #1433, #1449, #1450) - thanks @barjac!
    * Harden experimental tab layout persistence. (PR #1434) - thanks @barjac!
    * Fix right-click context menus dismissing before they can be read (GTK) (PR #1437) - thanks @barjac!
    * Unconditionally add new station to Heard Station list if first heard. (PR #1444)
    * Fix heard-stations callsign combo stuck-highlight, right-click behaviour, and a stale-index crash (PR #1448) - thanks @barjac!
    * Fix crash and long hang on main window close with an unresponsive rig (PR #1452) - thanks @barjac!
    * Fix Radio Frequency coloring on dark/light mode transition. (PR #1453)
    * Fix FreeDV Reporter column-order corruption and Last TX column width. (PR #1458) - thanks @barjac!
    * Fix waterfall/spectrum filling solid colour during half-duplex TX. (PR #1462) - thanks @barjac!
    * Windows/macOS: Zero audio on startup. (PR #1463)
    * Fix issue causing TX thread to use more CPU time than expected with no audio available. (PR #1465)
    * AppImage: stop forcing GDK_BACKEND=x11. (PR #1593)
2. Enhancements:
    * Add UDP broadcast of received callsigns. (PR #1367)
    * Add Time-Out Timer (TOT) capability to FreeDV. (PR #1366, #1398, #1405) - thanks @barjac!
    * Load last-used config file on restarts. (PR #1365, #1371)
    * Add "Set tune output to minimum" to Tune button context menu for safety. (PR #1378) - thanks @barjac!
    * Move Tune button into Control widget for improved usability. (PR #1377) - thanks @barjac!
    * Restore heard station list on launch. (PR #1358) - thanks @barjac!
    * Add momentary PTT option to FreeDV. (PR #1393)
    * Allow 8k sample rate for 'radio' devices. (PR #1416)
    * FreeDV Reporter: Connect to server via TLS by default. (PR #1422, #1427)
    * Block special characters in recording file name suffixes and default the voice keyer file selector to show .wav and .mp3. (PR #1424) - thanks @barjac!
    * Fix Voice Keyer/PTT context menu positioning under native Wayland. (PR #1438) - thanks @barjac!
    * Automatically start decoding on FreeDV startup. (PR #1436)
    * Remove "Clip" indicator from main window to reduce confusion. (PR #1461)
    * Use log scale for Level meter and take mic level before AGC. (PR #1464)
3. Build system:
    * Clear CMake deprecation warnings in FreeDV. (PR #1383, #1386)
    * Upgrade Hamlib to 4.7.2. (PR #1413)
    * Update wxWidgets to 3.3.3. (PR #1439)
    * Require C++20 to build FreeDV. (PR #1440)
    * Enable LTO/PGO for macOS .app build. (PR #1456)
    * Enable PGO for Windows builds. (PR #1457)
    * Add support for CCache. (PR #1328)
4. Other:
    * FlexRadio/KA9Q integrations moved to freedv-integrations repo. (PR #1368)
    * Improve tab save/load behavior on systems with wxWidgets 3.3+. (PR #1435)

## Earlier than V2.3.0

See [this](https://github.com/freedv/freedv-gui/blob/master/CHANGELOG_OLD.md) for more information about changes in versions prior to 2.3.0.

# References

* [FreeDV Web site](http://freedv.org)
* [FreeDV Technology Overview](https://github.com/drowe67/codec2/blob/master/README_freedv.md)
* [Digitalvoice mailing list](https://groups.google.com/forum/#!forum/digitalvoice)
 
