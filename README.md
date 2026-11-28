# Auto Repo & Addon Wizard

Repository Kodi per `repository.auto.repos` e `script.auto.repos`.

## Generazione locale

```sh
python3 build_repo.py --base-url "https://raw.githubusercontent.com/teox79/kodi-auto-repos/gh-pages/"
```

Lo script genera gli ZIP degli add-on, `addons.xml` e `addons.xml.md5`. Il workflow GitHub Actions li rigenera e li pubblica sul branch `gh-pages` a ogni push su `main`, oppure manualmente.
