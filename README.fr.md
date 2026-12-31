# Extended Weapon Customization (EWC)

[English](README.md) | **Français**

De nouveaux chargeurs pour six fusils de Grand Theft Auto VI, en vente chez l'armurier à côté de ceux d'origine. Par **S1N4Y**.

> **Bêta 0.9.** Mod gratuit et non officiel, sans lien avec Rockstar Games ni Take-Two Interactive, qui ne l'approuvent pas et n'en assurent pas le support.
> Ce projet ne contient aucun fichier du jeu. Il ne fournit ni le jeu ni un launcher, et ne peut pas t'aider à les obtenir.

## Ce qu'il ajoute

28 chargeurs : 14 modèles, chacun en métal et en polymère. Les chargeurs d'origine ne sont jamais remplacés.

| Arme | Large | En U | Tambour | Double tambour |
|---|---|---|---|---|
| Kozlov KZ-59 (AK) et Kozlov Hind | | 75 | 75 | 150 |
| Duke 556 | 60 | | 75 | 150 |
| Vom Feuer VF-G1 | 60 | | 75 | 150 |
| Hillinger Heathen | 60 | | 75 | |
| AdB FRA | 45 | | 60 | 100 |

| | |
|---|---|
| ![Duke 556, tambour 75 en polymère](docs/images/duke.jpg)<br>Duke 556, tambour 75 en polymère | ![Vom Feuer VF-G1, double tambour 150 en polymère](docs/images/vfg1.jpg)<br>Vom Feuer VF-G1, double tambour 150 en polymère |
| ![Kozlov KZ-59 (AK), chargeur en U 75 en métal](docs/images/kz59.jpg)<br>Kozlov KZ-59 (AK), chargeur en U 75 en métal | ![Kozlov Hind, tambour 75 en métal](docs/images/hind.jpg)<br>Kozlov Hind, tambour 75 en métal |
| ![Hillinger Heathen, chargeur large 60 en métal](docs/images/heathen.jpg)<br>Hillinger Heathen, chargeur large 60 en métal | ![AdB FRA, double tambour 100 en polymère](docs/images/fra.jpg)<br>AdB FRA, double tambour 100 en polymère |

- Des gestes de rechargement faits pour les gros chargeurs.
- L'arme dans le dos et la main avant sont réglées selon la taille du chargeur.
- Les noms suivent la langue du jeu (13 langues).

### AK sans crosse

Achète une fois la crosse « Sans » pour ton AK chez l'armurier. Ensuite, retire ou remets la crosse depuis la roue des armes, avec le bouton **Personnaliser**. Sans crosse, l'AK est plus maniable mais moins précise.

![L'AK avec sa crosse, puis sans](docs/images/stock_on_off.jpg)

![Roue des armes : retirer la crosse, puis la remettre](docs/images/weapon_wheel.jpg)

## Ce qu'il faut

- GTA VI en version 1.0.2.1
- [VISE](https://github.com/letilav0/VISE) 0.9.10 ou plus récent
- Windows 10 ou 11, 64 bits
- 700 Mo libres

## Installer

1. Télécharge `EWC_0.9_beta.zip` dans la [dernière version](../../releases/latest). N'utilise pas le bouton vert **Code** : il ne donne que le code source.
2. Dézippe **tout** le dossier. Ne lance pas l'installateur depuis l'intérieur du zip.
3. Ferme le jeu et ton launcher.
4. Double-clique sur `Installer.cmd`.
5. Vérifie le launcher et le dossier du jeu. S'il en manque un, clique sur **Parcourir**.
6. Quand toutes les lignes sont vertes, clique sur **Installer**. Il faut 2 à 10 minutes.
7. Lance le jeu. Les chargeurs sont en vente chez l'armurier.

![La fenêtre de l'installateur](docs/images/installer.png)

La fenêtre s'ouvre en anglais, ou en français sur un Windows français. Un bouton en haut à droite change la langue.

## Désinstaller

Ferme le jeu et le launcher, relance `Installer.cmd`, choisis ton launcher et clique sur **Désinstaller**.
Ta sauvegarde reste utilisable. Les chargeurs du mod disparaissent de tes armes : équipe-en un autre au magasin.

## Ce que fait l'installateur

Il lit quelques fichiers du jeu, fabrique les chargeurs sur ton PC à partir de notre travail et de morceaux de ton jeu, contrôle chaque fichier, puis les ajoute à ton launcher.
Il ne change jamais le dossier du jeu et ne se connecte pas à Internet. Si quelque chose rate, il remet tout comme avant.

## Défauts connus

- **AK, Lucia, double tambour 150 :** la main avant est mal placée en visée.
- **Heathen, rechargement d'un chargeur entamé :** le chargeur est décalé d'environ 15 cm pendant le geste. Le corriger lui ferait toucher l'avant-bras droit du personnage.
- **AdB FRA, double tambour 100 :** arme à gauche, le chargeur passe très près du corps de Jason (environ 2 cm, calculé).
- Les messages du mod dans `vise.log` sont en français.
- L'installateur affiche « VISE ? est installé » quand il n'arrive pas à lire la version de VISE. Dans ce cas, vérifie toi-même que tu as la 0.9.10 ou plus récente.
- **Encore peu testé :** l'installation, la mise à jour et la désinstallation ont été vérifiées en jeu sur un seul PC. Les retours sont bienvenus.

## Signaler un problème

Ouvre une [issue](../../issues), en anglais ou en français, avec ta version de VISE, l'arme, le chargeur et le personnage. Si l'installation a raté, ajoute `journal.txt`, à côté de `Installer.cmd`. Il contient des chemins de dossiers : retire d'abord ton nom d'utilisateur Windows.

Merci de ne poster ni fichier du jeu, ni lien vers le jeu.

## Code source

| Dossier | Contenu |
|---|---|
| `mod/scripts` | scripts Luau : magasin, roue des armes, crosse |
| `mod/plugins` | plugins C pour VISE |
| `installer` | installateur en Python et code qui fabrique les chargeurs |
| `docs` | [comment le compiler](docs/BUILDING.md) (en anglais) |

Les commentaires sont en anglais. Les noms de fichiers et de variables sont en français.

## Licence

- **Installateur :** GPL-3.0 seule.
- **Mod, chargeurs, dessins et gestes :** tu peux les partager et les réutiliser dans ton mod, à condition de citer **S1N4Y** et que ça reste gratuit.

Détails dans [LICENSE.md](LICENSE.md).

## Crédits

- [VISE](https://github.com/letilav0/VISE), par letilav0
- [SixNG](https://github.com/holdmysocks/SixNG), pour la façon de lire les gestes
- bc7enc, par Richard Geldreich, Jr.

Grand Theft Auto et tous les noms associés appartiennent à leurs propriétaires.
