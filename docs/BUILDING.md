# Building EWC

The release is built from this code plus data that is not in the repository: the packages with the magazines, artwork and animations (`programme\paquets`), `catalogue.json`, Python and NumPy. Take those from the release.

## Plugins

You need Python, [Zig](https://pypi.org/project/ziglang/) and the VISE headers.

```
pip install ziglang==0.17.1
git clone --branch v0.9.10 https://github.com/letilav0/VISE
```

Run this for each file in `mod/plugins` (here `ak_tambours`):

```
python -m ziglang cc -target x86_64-windows-gnu -shared -O2 -Wall -Wextra -IVISE/sdk/include -o ak_tambours.asi mod/plugins/ak_tambours.c
```

Built this way, the code and data of the four plugins match the 0.9 release. Only the build identifier differs.

| Plugin | Role |
|---|---|
| `ak_tambours` | creates the magazines in memory, reload animations, position on the back, front hand |
| `ak_bouchon` | lets the shop sell the empty AK stock |
| `ak_natif` | shows the stock icon and button in the weapon wheel |
| `ak_lecture` | fast memory reads for the weapon wheel script |

## Texture compressor

From `installer/compressor`:

```
python -m ziglang c++ -target x86_64-windows-gnu -std=c++20 -O2 -ffp-contract=off -mcpu=x86_64 -shared -s -o compresse.dll compresse.cpp bc7enc.cpp
```

Keep `-ffp-contract=off`. Without it some blocks come out different and the installer refuses them.

## Putting it together

Files go here in the release folder:

| From | To |
|---|---|
| `installer/*.py`, `compresse.dll` | `programme\code` |
| `installer/compressor/*` | `programme\code\source_compresse` |
| `mod/scripts/*.luau` | `programme\mod\scripts` |
| the four `.asi` files | `programme\mod\plugins` |

`catalogue.json` holds the size and SHA-256 of every installed file. If you change a script or a plugin, update its entry, or the installer will refuse it.
