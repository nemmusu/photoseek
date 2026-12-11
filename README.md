<p align="center">
  <img src="assets/icon.png" width="112" alt="PhotoSeek icon">
</p>

<h1 align="center">PhotoSeek</h1>

<p align="center">
  <b>Find any photo by describing it in your own words: private, offline AI photo search for Windows and Linux.</b>
</p>

<p align="center">
  <a href="https://github.com/nemmusu/photoseek/releases/latest"><img alt="Download for Windows" src="https://img.shields.io/badge/Download-Windows%2010%2F11-3b6fd9?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/nemmusu/photoseek/releases/latest"><img alt="Download for Linux" src="https://img.shields.io/badge/Download-Linux%20x64-e95420?style=for-the-badge&logo=linux&logoColor=white"></a>
</p>

<p align="center">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-informational">
  <img alt="Runs offline" src="https://img.shields.io/badge/runs-100%25%20offline-success">
  <img alt="Photos never uploaded" src="https://img.shields.io/badge/photos-never%20uploaded-success">
  <img alt="Built with Python and Qt" src="https://img.shields.io/badge/built%20with-Python%20%2B%20Qt-blue">
  <img alt="AI engine llama.cpp" src="https://img.shields.io/badge/AI%20engine-llama.cpp-orange">
</p>

---

Thousands of photos, no tags, no albums, and you need *that one picture of the red car*, *the
scanned passport* or *every photo with a dog in it*? Type what you are looking for, choose a
folder, press **Start search**.

PhotoSeek looks at every picture with a **vision AI model that runs on your own computer**, so
your photos are never uploaded anywhere: no account, no cloud, no subscription. After a one-time
download it works completely offline.

<p align="center">
  <img src="docs/screenshot-results.png" width="860" alt="PhotoSeek searching for cars, dogs, cats, documents and beaches: the matching photos are shown with one category per search term">
</p>

<p align="center">
  <img src="docs/screenshot-categories.png" width="860" alt="Clicking the cats category shows only the photos with cats">
</p>

<p align="center"><sub>A real search on public-domain sample photos (<a href="docs/CREDITS.md">credits</a>).</sub></p>

## Features

- **Search photos by description.** "receipts", "people at the beach", "red car at night",
  "a cat on a sofa". English is recommended: the AI model is small and efficient, and
  English is the language it understands best.
- **Several things in one search.** Separate them with commas (`people, cars, documents`).
  Results are grouped into **categories** you can click to see one, several or all of them.
- **100% local and private.** The AI runs on your graphics card or processor; nothing leaves
  your PC.
- **Looks inside zip files** and sub-folders. Works with JPEG, PNG, WebP, HEIC/HEIF (iPhone
  photos), BMP, TIFF and GIF.
- **Fast on a gaming GPU.** Several photos are analysed at once; the speed depends on your
  graphics card.
- **Resumes where it stopped.** Close it halfway through a big library and continue later
  without analysing the same photos again.
- **Save the results** as copies in a folder, keeping the original names, adding text before
  or after each name, or renaming them one by one. Your originals are never moved or changed.
- **Windows and Linux.** Clean installer and uninstaller on both, no administrator or root
  rights needed; the uninstaller can also remove the downloaded AI files.

## Download and install

### Windows

1. Download **`PhotoSeek-Setup-<version>.exe`** from the
   [latest release](https://github.com/nemmusu/photoseek/releases/latest).
2. Run it. Windows SmartScreen may warn about an unknown publisher because the installer is
   not code-signed: choose **More info → Run anyway**.

### Linux (Ubuntu, Debian, Mint, Fedora, Arch and others)

Three downloads, all on the [latest release](https://github.com/nemmusu/photoseek/releases/latest).
Each one already contains everything PhotoSeek needs (Python, Qt and the other libraries):
nothing else to install.

| Download | Best for | How |
| --- | --- | --- |
| `photoseek_<version>_amd64.deb` | **Ubuntu, Debian, Linux Mint, Pop!_OS** | Double-click it, or `sudo apt install ./photoseek_*_amd64.deb` |
| `PhotoSeek-<version>-linux-x64` | **Any distribution**, nothing to install (portable) | `chmod +x PhotoSeek-*-linux-x64` and run it |
| `PhotoSeek-<version>-linux-x64.tar.gz` | **Any distribution**, installed for your user only, no `sudo` | see below |

With the `.tar.gz`:

```bash
tar -xzf PhotoSeek-*-linux-x64.tar.gz
cd PhotoSeek-*-linux-x64
./install.sh
```

After installing, open **PhotoSeek** from the applications menu, or run `photoseek`.

To uninstall it: `sudo apt remove photoseek` for the `.deb`, `~/.local/lib/photoseek/uninstall.sh`
for the `.tar.gz`; the portable file is just deleted. The downloaded AI files are in
`~/.local/share/PhotoSeek`.

### First start

On first start PhotoSeek detects your hardware and offers to download, once:
   - the **AI engine**: the official [llama.cpp](https://github.com/ggml-org/llama.cpp) build
     for your hardware (see the table below);
   - the **vision model** [LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B-GGUF) by
     Liquid AI (about 1.5 GB).

   Downloads can be paused and resume where they stopped.

### What runs it, and what to choose

PhotoSeek uses the official llama.cpp builds, on both Windows and Linux, so it runs on
practically any PC. It picks the right one for you; you can change it in the setup window.

| Hardware | Engine build | Engine download | Notes |
| --- | --- | --- | --- |
| **NVIDIA** graphics card | CUDA | about 0.7 GB | **Best choice**: the fastest |
| **AMD or Intel** graphics card (also integrated) | Vulkan | about 40 MB | Fully supported; a dedicated card is faster than an integrated one |
| No usable graphics card | Processor only | about 25 MB | Works, but searches take much longer |

### Requirements

- **Windows 10 (version 1809) or 11, 64-bit**, or **64-bit Linux** with a desktop (Ubuntu 24.04
  or newer, or a distribution of the same age or newer; X11 or Wayland).
- **NVIDIA on Linux:** the proprietary NVIDIA driver must be installed. **AMD/Intel on Linux:**
  the Mesa Vulkan driver (package `mesa-vulkan-drivers` on Ubuntu, usually already there).
- **Graphics card with 4 GB of memory or more** recommended. With more memory PhotoSeek
  analyses more photos at once and goes faster.
- **Disk space:** about 3 GB with an NVIDIA card, about 2 GB otherwise (program, engine and
  model). An SSD makes scanning large folders faster.
- **Internet** only for the first-time download.

## How to use

1. **Describe** what you are looking for: one thing (`dogs`), several things separated by
   commas (`dogs, cats, horses`), or a detailed description for specific photos
   (`red car at night`). We recommend English: PhotoSeek uses a small, efficient vision
   model, and English is where it gives the best results.
2. **Add** the folders, zip files or photos to search, with the buttons or by drag and drop.
3. **Start search.** Matching photos appear while the search runs.
4. With several things, click the **categories** above the results to filter them.
5. Select the photos you want (or none, to take all those shown) and press **Save photos…**.

**Tips**

- Tick *Also include details and related things* for more results, untick it for fewer
  wrong ones.
- Wrong result? Select it and press **Delete**: it is removed from that search for good. Your
  file is not deleted.
- *Settings → Image detail* finds small things better, at the cost of speed.

## Privacy

PhotoSeek only connects to the internet the first time, to download the AI engine (from
GitHub) and the vision model (from Hugging Face). Searching never sends anything anywhere.
Settings, AI components and saved searches are stored in `%LOCALAPPDATA%\PhotoSeek` on Windows
and in `~/.local/share/PhotoSeek` on Linux.

## FAQ

**Does it work on Linux?**
Yes: a `.deb` for Ubuntu, Debian and Mint, a portable executable and a `.tar.gz` for any other
64-bit distribution (Fedora, Arch, openSUSE…). It uses CUDA, Vulkan or the processor exactly
like on Windows.

**Does it work without an NVIDIA graphics card?**
Yes. It uses Vulkan on other graphics cards and can run on the processor alone, more slowly.

**Does it change or move my photos?**
No. It only reads them. "Save photos" makes copies.

**Which language should I search in?**
English is recommended. PhotoSeek uses a small, efficient vision model so that it runs fast
on ordinary PCs, and a model this size understands English best. Other languages can work too,
but usually find fewer photos and less reliably. Simple words work best: `dog` rather than `my doggo`.

**How do I uninstall it?**
Windows: Start menu → *Uninstall PhotoSeek*, or *Settings → Apps → Installed apps*.
Linux: run `~/.local/lib/photoseek/uninstall.sh`. You are asked whether to remove the
downloaded AI components too.

**Can I use my own model?**
Yes: *Settings → Advanced* lets you choose your own `llama-server`, GGUF model and
`mmproj` file.

## Build from source

Needs Python 3.9+.

**Windows** (result: `dist\PhotoSeek-Setup-<version>.exe`, built with PyInstaller and Inno
Setup, which is fetched into `tools\` if it is not installed):

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

**Linux** (result in `dist/`: the portable executable, the `.tar.gz` and the `.deb`; build on
the oldest distribution you want to support, since the packages run on that one and newer
ones):

```bash
./build.sh
```

To run it from source on either system:

```bash
pip install -r requirements.txt
python photoseek.py
```

| File | Purpose |
| --- | --- |
| `photoseek.py` | User interface (PySide6 / Qt) |
| `engine.py` | Scanning, AI engine management, classification, saved searches |
| `components.py` | Hardware detection and component downloads |
| `installer/photoseek.iss` | Installer and uninstaller (Inno Setup) |
| `build.ps1`, `build.sh` | One-command build for Windows and for Linux |
| `installer/linux/` | Linux installer and uninstaller |
| `assets/` | Icon and the script that draws it |

## Third-party software and licences

PhotoSeek is built with [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT),
[Qt for Python / PySide6](https://doc.qt.io/qtforpython/) (LGPL),
[Pillow](https://python-pillow.org/) and [pillow-heif](https://github.com/bigcat88/pillow_heif).

The AI engine and the vision model are downloaded from their publishers and are subject to
their own licences. The vision model, LFM3-VL-2B, is released by Liquid AI under the
[LFM Open License v1.0](https://huggingface.co/LiquidAI/LFM3-VL-2B-GGUF/blob/main/LICENSE),
which is not an open-source licence: commercial use is only licensed to organisations below
USD 10 million in annual revenue. Read it before using the model commercially.

---

<sub>Keywords: AI photo search, search photos by description, find photos on PC, local image
search, offline photo finder, private photo search, vision language model, llama.cpp GUI,
photo organizer for Windows and Linux, Ubuntu photo search app, Linux image search GUI,
find pictures in zip files, HEIC photo search, Google Photos alternative without cloud.</sub>
