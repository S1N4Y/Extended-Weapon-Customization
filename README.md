# Extended Weapon Customization (EWC)

**English** | [Français](README.fr.md)

New magazines for six Grand Theft Auto VI rifles, sold at the gun shop next to the original ones. By **S1N4Y**.

> **Beta 0.9.** Free, unofficial mod. Not affiliated with, endorsed by or supported by Rockstar Games or Take-Two Interactive.
> This project contains no game file. It does not provide the game or a launcher, and cannot help you get them.

## What it adds

28 magazines: 14 designs, each in metal and in polymer. The original magazines are never replaced.

| Weapon | Extended | Long curved | Drum | Double drum |
|---|---|---|---|---|
| Kozlov KZ-59 (AK) and Kozlov Hind | | 75 | 75 | 150 |
| Duke 556 | 60 | | 75 | 150 |
| Vom Feuer VF-G1 | 60 | | 75 | 150 |
| Hillinger Heathen | 60 | | 75 | |
| AdB FRA | 45 | | 60 | 100 |

| | |
|---|---|
| ![Duke 556, 75-round polymer drum](docs/images/duke.jpg)<br>Duke 556, 75-round polymer drum | ![Vom Feuer VF-G1, 150-round polymer double drum](docs/images/vfg1.jpg)<br>Vom Feuer VF-G1, 150-round polymer double drum |
| ![Kozlov KZ-59 (AK), 75-round metal long curved magazine](docs/images/kz59.jpg)<br>Kozlov KZ-59 (AK), 75-round metal long curved magazine | ![Kozlov Hind, 75-round metal drum](docs/images/hind.jpg)<br>Kozlov Hind, 75-round metal drum |
| ![Hillinger Heathen, 60-round metal extended magazine](docs/images/heathen.jpg)<br>Hillinger Heathen, 60-round metal extended magazine | ![AdB FRA, 100-round polymer double drum](docs/images/fra.jpg)<br>AdB FRA, 100-round polymer double drum |

- Reload animations made for the big magazines.
- The weapon on the back and the front hand are adjusted to the size of the magazine.
- Item names follow the game's language (13 languages).

### AK without a stock

Buy the "None" stock once for your AK at the gun shop. After that, remove or attach the stock from the weapon wheel, with the **Customize** button. Without the stock, the AK handles better but is less accurate.

![The AK with its stock, then without it](docs/images/stock_on_off.jpg)

![Weapon wheel: Remove stock, then Attach stock](docs/images/weapon_wheel.jpg)

## Requirements

- GTA VI version 1.0.2.1
- [VISE](https://github.com/letilav0/VISE) 0.9.10 or newer
- Windows 10 or 11, 64-bit
- 700 MB of free space

## Install

1. Download `EWC_0.9_beta.zip` from the [latest release](../../releases/latest). Do not use the green **Code** button: it only gives the source code.
2. Extract the **whole** folder. Do not start the installer from inside the zip.
3. Close the game and your launcher.
4. Double-click `Installer.cmd`.
5. Check the launcher and the game folder. Use **Browse** if one is missing.
6. When every line is green, click **Install**. It takes 2 to 10 minutes.
7. Start the game. The magazines are on sale at the gun shop.

![The installer window](docs/images/installer.png)

The window opens in English, or in French on a French Windows. A button at the top right switches between the two.

## Uninstall

Close the game and the launcher, start `Installer.cmd` again, pick your launcher and click **Uninstall**.
Your save stays usable. Magazines from the mod disappear from your weapons: equip another one at the shop.

## How the installer works

It reads a few game files, builds the magazines on your PC from our own work and pieces of your game, checks each file, then adds them to your launcher.
It never changes the game folder and never connects to the Internet. If something fails, it puts everything back.

## Known issues

- **AK, Lucia, 150 double drum:** the front hand does not sit well when aiming.
- **Heathen, reloading a partly used magazine:** the magazine is about 15 cm off during the animation. Fixing it would make it touch the character's right forearm.
- **AdB FRA, 100 double drum:** with the weapon on the left side, the magazine comes very close to Jason's body (about 2 cm, calculated).
- `vise.log` messages from the mod are in French.
- The installer shows "VISE ? is installed" when it cannot read the VISE version. In that case, check yourself that you have 0.9.10 or newer.
- **Little tested so far:** installing, updating and uninstalling were checked in game on a single PC. Reports are welcome.

## Report a problem

Open an [issue](../../issues) with your VISE version, the weapon, the magazine and the character. If the installation failed, add `journal.txt`, which is next to `Installer.cmd`. It contains folder paths: remove your Windows user name first.

Please do not post game files or links to the game.

## Source code

| Folder | Contents |
|---|---|
| `mod/scripts` | Luau scripts: shop, weapon wheel, stock |
| `mod/plugins` | C plugins for VISE |
| `installer` | Python installer and the code that builds the magazines |
| `docs` | [How to build it](docs/BUILDING.md) |

Comments are in English. File and variable names are in French.

## Licence

- **Installer:** GPL-3.0-only.
- **Mod, magazines, artwork and animations:** share them and reuse them in your own mod, as long as you credit **S1N4Y** and keep it free.

Details in [LICENSE.md](LICENSE.md).

## Credits

- [VISE](https://github.com/letilav0/VISE) by letilav0
- [SixNG](https://github.com/holdmysocks/SixNG), for the way animations are read
- bc7enc by Richard Geldreich, Jr.

Grand Theft Auto and all related names belong to their owners.
