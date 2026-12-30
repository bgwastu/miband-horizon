# Horizon

A minimalist watch face for Xiaomi Smart Bands. The sky above the horizon changes through the day.

![A day passing on Horizon, and the same face in the rain](docs/horizon.gif)

- Weekday and date (`WED 30/12`)
- Nine skies, from night to sunrise, day and sunset
- Battery always visible: **red** below 20%, **yellow** with a bolt while charging
- Rain falls behind the time when it's raining. It moves for 4 seconds each time the screen wakes, then stops to save battery
- Simple, dim always-on screen

![Morning, sunset, low battery, charging and always-on](docs/preview.png)

## Install

**1. Download the file for your band**

| Band | File |
|---|---|
| Smart Band 10, 11 | [horizon-band10-band11.face](https://github.com/bgwastu/miband-horizon/releases/download/v0.2.0/horizon-band10-band11.face) |
| Smart Band 9 | [horizon-band9.face](https://github.com/bgwastu/miband-horizon/releases/download/v0.2.0/horizon-band9.face) |
| Smart Band 8 Pro, 9 Pro, 10 Pro | [horizon-band8pro-9pro-10pro.face](https://github.com/bgwastu/miband-horizon/releases/download/v0.2.0/horizon-band8pro-9pro-10pro.face) |

**2. Send it to the band (Android)**

Xiaomi's Mi Fitness app can't install custom faces, so you need [Notify for Xiaomi](https://play.google.com/store/apps/details?id=com.mc.xiaomi1):

1. In Android settings, turn **off** the *Nearby devices* permission for Mi Fitness and turn it **on** for Notify.
2. In Notify, open the watch face section, choose the downloaded file and install it. If Notify doesn't accept `.face`, rename the file to end in `.bin`.
3. Turn the *Nearby devices* permission back **on** for Mi Fitness and **off** for Notify.

You only do this once. The face stays on the band. The rain uses the weather from Mi Fitness, so keep weather updates on. If you already use [Gadgetbridge](https://gadgetbridge.org), open the file with it instead.

> **Status: early version.** All three files pass the simulator tests. On a real band, the same code has only been checked on a Smart Band 10, with different artwork and before rain was added. Rain and the other bands still need confirming. Faulty watch faces can make a band restart or freeze. If that happens, switch to another face and delete this one. Please [open an issue](https://github.com/bgwastu/miband-horizon/issues) to say whether it works on yours.

**Not supported:** Smart Band 8 and older, and the Active models. They can't run scripted watch faces.

## Change it

You need [uv](https://docs.astral.sh/uv/). Colours, sizes and skies are at the top of `build.py`, and the behaviour is in `main.lua`.

```sh
uv run build.py        # writes dist/*.face
uv run tests/sheet.py  # redraws the pictures in docs/
```

The simulator tests and the GIF recorder are in `tests/`. Each file says how to run it at the top.

## Credits

Inspired by Xiaomi's own Horizon watch face. All artwork here is original and drawn by `build.py`. This project isn't affiliated with Xiaomi.

The file format was worked out by [band10-toolkit](https://github.com/utsabfdahal/band10-toolkit), [EasyFace](https://github.com/m0tral/EasyFace) and [Chrome Dino Watchface](https://github.com/mikedigriz/Chrome-Dino-Watchface). Tests run in [band-face-viewer](https://github.com/hassan-xsf/band-face-viewer).

## License

[MIT](LICENSE). The Krona One font has its own licence, the [SIL Open Font License](fonts/OFL.txt).
