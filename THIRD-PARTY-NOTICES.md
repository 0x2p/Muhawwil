# Third-party notices for مُحوّل 1.1.0

The original مُحوّل source is published under GNU AGPL-3.0-only. Third-party components retain their own copyright and license terms.

| Component | Distributed build and license | Corresponding source |
| --- | --- | --- |
| PyMuPDF and MuPDF | PyMuPDF 1.28.2, Windows x64, redistributed under AGPL-3.0. PyMuPDF is maintained by Artifex. | See `pymupdf-1.28.2.tar.gz` from [PyPI](https://pypi.org/project/PyMuPDF/1.28.2/#files) and `mupdf-1.28.2-source.tar.gz` from [Artifex](https://mupdf.com/downloads/archive/mupdf-1.28.2-source.tar.gz). |
| FFmpeg and ffprobe | FFmpeg-Builds Windows x64 static GPL build `n9.1-34-g0cad0744d7-20261211`. GPL version 3 or later according to the executable. مُحوّل launches these tools as separate processes. | See `FFmpeg-Win64-GPL-Corresponding-Source.zip`. The [pinned build recipe](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/572b5a81cf03f3b5cee8763e21d8bac1201edf0b) contains the dependency revisions, source locations, patches and build scripts. See `FFmpeg-buildconf.txt` for the actual binary configuration. |
| GSAP | Version 3.15.0, used for the interface animations. The original notices remain in the vendored file. | [GSAP Standard License](https://gsap.com/standard-license). Vendored GSAP keeps this separate license. |
| IBM Plex Sans Arabic | SIL Open Font License 1.1. | See `public/fonts/OFL.txt`. |

The installation also includes dependency metadata and notices in `THIRD-PARTY.json` and alongside the dependency files. The original FFmpeg license is at `.engines/ffmpeg/LICENSE`; PyMuPDF includes its own `COPYING`. The Microsoft WebView2 bootstrapper retains Microsoft's terms and signature.

The FFmpeg binaries are from the [December 11, 2026 build](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-11-12-45). That build's pinned recipe and sources should stay accessible without charge for as long as this installer is distributed.

[Matching third-party source archives for the unchanged binaries](https://github.com/0x2p/Muhawwil/releases/tag/v1.0.0)
