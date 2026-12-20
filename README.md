# Kodi Add-ons

**FenSelect 0.1.0 is a private test build for Kodi.** Play a movie or episode to rank eligible sources locally. Stop and play the same title within two minutes to skip that file. Playback Options opens the manual choices. Audio and subtitles changes or forgets a saved language choice.

## Build and check

Use Git and Python 3.9+ from the repository root.

```sh
git submodule update --init --depth 1 upstream/FenLightPlus
python3 tools/build.py
python3 -m unittest discover -s tests -v
```

The build generates `dist/plugin.video.fenselect-0.1.0.zip` from the pinned Git tree, integration patches in `tools/`, and modules under `addons/plugin.video.fenselect/`. Build before testing to exercise the integrated resolver. The generated add-on uses its own settings and profile. Configure your own TMDB key, provider account and external scraper in FenSelect. The upstream updater is disabled.

Live Kodi playback, provider responses, and Raspberry Pi performance still need verification. The ZIP stays local while upstream distribution rights remain unresolved. See the [roadmap](docs/fenselect-plan.md) for test coverage and open work.

| If you want to… | Start here |
| --- | --- |
| Understand why file size matters and how the three profiles will behave | [Ranking and worked examples](docs/fenselect-plan.md#ranking-by-file-size-and-quality) |
| Find the existing filters, settings, and retry loop | [Fen Light+ integration map](docs/upstream.md) |
| Pick up the next development task | [Milestones](docs/fenselect-plan.md#implementation-order) and [contributor instructions](AGENTS.md) |

Based on Fen Light+ by thejason40 and Fen and Fen Light by Tikipeter. See [provenance and build boundaries](docs/upstream.md#private-build-boundary).
