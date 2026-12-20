# Kodi Add-ons

**FenSelect 0.1.0 is available for Kodi.** Play a movie or episode to rank eligible sources locally. Stop and play the same title within two minutes to skip that file. Playback Options opens the manual choices. Audio and subtitles changes or forgets a saved language choice.

## Install from ZIP

1. Download [plugin.video.fenselect-0.1.0.zip](https://raw.githubusercontent.com/ColePoulos1/kodi-addons/v0.1.0/packages/plugin.video.fenselect-0.1.0.zip).
2. In Kodi, open **Settings → System → Add-ons** and enable **Unknown sources** if needed.
3. Open **Add-ons → Install from zip file** and select the downloaded ZIP.
4. Open FenSelect and configure your TMDB key, provider account, and external scraper. FenSelect uses its own settings and profile.

The maintainer tested FenSelect in Kodi and reported that it worked well. Install future versions from their ZIPs. [GitHub releases](https://github.com/ColePoulos1/kodi-addons/releases)

## Build and check

Use Git and Python 3.9+ from the repository root.

```sh
git submodule update --init --depth 1 upstream/FenLightPlus
python3 tools/build.py
python3 -m unittest discover -s tests -v
```

The build generates `dist/plugin.video.fenselect-0.1.0.zip` from the pinned Git tree, integration patches in `tools/`, and modules under `addons/plugin.video.fenselect/`. Build before testing to exercise the integrated resolver.

All 17 automated tests passed for 0.1.0. The roadmap covers the remaining playback scenarios and Pi performance measurements. [FenSelect roadmap](docs/fenselect-plan.md)

| If you want to… | Start here |
| --- | --- |
| Understand why file size matters and how the three profiles will behave | [Ranking and worked examples](docs/fenselect-plan.md#ranking-by-file-size-and-quality) |
| Find the existing filters, settings, and retry loop | [Fen Light+ integration map](docs/upstream.md) |
| Pick up the next development task | [Milestones](docs/fenselect-plan.md#implementation-order) and [contributor instructions](AGENTS.md) |

Based on Fen Light+ by thejason40 and Fen and Fen Light by Tikipeter. See [build and release provenance](docs/upstream.md#build-and-release).
