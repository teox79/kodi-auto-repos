import os
import re
import time
import json
import base64
import zlib
import zipfile
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))
CONFIG_FILE = os.path.join(ADDON_PATH, "repos.json")
ADDON_PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
MANAGED_ADDONS_FILE = os.path.join(ADDON_PROFILE, "wizard_managed_addons.json")
ADDON_NAME = ADDON.getAddonInfo("name")
ICON = os.path.join(ADDON_PATH, "resources", "icon.png")
ICON_CACHE = os.path.join(ADDON_PROFILE, "icons")
DATABASE_PATH = xbmcvfs.translatePath("special://database/")

# Palette (Kodi ARGB names/hex)
C_ACCENT = "FF12A0C7"
C_OK = "FF7CC47F"
C_UPDATE = "FFF2B544"
C_NEW = "FF6FB7FF"
C_DANGER = "FFE5604D"
C_MUTED = "FF9A9A9A"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Kodi/21.0"
ADDONS_PATH = xbmcvfs.translatePath("special://home/addons/")
PACKAGES_PATH = xbmcvfs.translatePath("special://home/addons/packages/")
SOURCES_FILE = xbmcvfs.translatePath("special://userdata/sources.xml")

DEFAULT_CATALOG = [
    {
        "key": "groove360",
        "name": "Groove360",
        "desc": "Cinema, Serie TV, Live TV e intrattenimento italiano",
        "source_url": "https://thegroove360.org/addons/",
        "repo_dir": "https://thegroove360.org/addons/repo/",
        "zip_pattern": r'href=["\']([^"\']*thegroove[^"\']*\.zip)["\']',
        "direct_zip_url": "",
        "suggested_addons": [
            {"id": "plugin.video.thegroove360", "label": "TheGroove360 (Film, Serie TV, Sport e Canali Live)"}
        ]
    },
    {
        "key": "stream4me",
        "name": "Stream4Me",
        "desc": "Streaming on-demand italiano da siti web",
        "source_url": "https://stream4me.github.io/repo/",
        "repo_dir": "https://stream4me.github.io/repo/",
        "zip_pattern": r'href=["\']([^"\']*S4Me-installer\.zip)["\']',
        "direct_zip_url": "",
        "suggested_addons": [
            {"id": "plugin.video.s4me", "label": "Stream4Me (Film, Serie TV, Anime e Documentari ITA)"}
        ]
    },
    {
        "key": "worldlivetv",
        "name": "WorldLiveTV",
        "desc": "Liste TV internazionali, sport e canali in chiaro",
        "source_url": "https://worldlivetv.github.io/repo/",
        "repo_dir": "https://worldlivetv.github.io/repo/",
        "zip_pattern": r'href=["\']([^"\']*repository\.wltv[^"\']*\.zip)["\']',
        "direct_zip_url": "",
        "suggested_addons": [
            {"id": "plugin.video.wltvhelper", "label": "World Live TV (Canali TV Live Italia e Mondo)"},
            {"id": "inputstream.adaptive", "label": "InputStream Adaptive (necessario per i canali live in streaming)"},
            {"id": "pvr.iptvsimple", "label": "PVR IPTV Simple Client (canali nella sezione TV con guida programmi)"}
        ]
    },
    {
        "key": "plexkodiconnect",
        "name": "PlexKodiConnect",
        "desc": "Integrazione nativa del tuo server Plex nella libreria Kodi",
        "source_url": "https://croneter.github.io/pkc-source/",
        "repo_dir": "https://croneter.github.io/pkc-source/",
        "zip_pattern": r'href=["\']([^"\']*repository\.plexkodiconnect\.Kodi-Nexus\.STABLE\.zip)["\']',
        "direct_zip_url": "",
        "suggested_addons": [
            {"id": "plugin.video.plexkodiconnect", "label": "PlexKodiConnect (Sincronizzazione diretta librerie Plex)"}
        ]
    },
    {
        "key": "vavoo",
        "name": "Vavoo",
        "desc": "VAVOO.TO tramite Michaz Repository (richiede ResolveURL da Gujal)",
        "source_url": "https://michaz1988.github.io/",
        "repo_dir": "https://michaz1988.github.io/repo/repository.michaz/",
        "zip_pattern": r'href=["\']([^"\']*repository\.michaz[^"\']*\.zip)["\']',
        "direct_zip_url": "",
        "icon": "https://michaz1988.github.io/repo/plugin.video.vavooto/icon.png",
        "requires_repositories": ["gujal"],
        "suggested_addons": [
            {
                "id": "plugin.video.vavooto",
                "label": "VAVOO.TO",
                "icon": "https://michaz1988.github.io/repo/plugin.video.vavooto/icon.png",
                "requires_addons": [
                    "script.module.requests",
                    "script.module.certifi",
                    "script.module.idna",
                    "script.module.resolveurl",
                    "script.module.dateutil",
                    "inputstream.adaptive",
                    "inputstream.ffmpegdirect",
                    "script.module.infotagger"
                ]
            }
        ]
    },
    {
        "key": "gujal",
        "name": "Gujal Addons Repository",
        "desc": "Repository per ResolveURL, necessario a Vavoo",
        "source_url": "https://michaz1988.github.io/",
        "repo_dir": "https://michaz1988.github.io/repo/repository.gujal/",
        "zip_pattern": r'href=["\']([^"\']*repository\.gujal[^"\']*\.zip)["\']',
        "direct_zip_url": "",
        "icon": "https://michaz1988.github.io/repo/repository.gujal/icon.png",
        "suggested_addons": []
    }
]


def parse_version_tuple(ver_str):
    if not ver_str:
        return (0,)
    parts = re.findall(r"\d+", str(ver_str))
    return tuple(int(p) for p in parts) if parts else (0,)


def get_installed_addon_version(addon_id):
    if not addon_id:
        return None
    xml_path = os.path.join(ADDONS_PATH, addon_id, "addon.xml")
    if os.path.exists(xml_path):
        try:
            return ET.parse(xml_path).getroot().attrib.get("version")
        except Exception:
            pass
    # Some ZIPs (e.g. S4Me-installer.zip) unpack into a folder whose name differs
    # from the add-on id, so fall back to Kodi's own index (includes disabled add-ons).
    payload = {
        "jsonrpc": "2.0",
        "method": "Addons.GetAddonDetails",
        "params": {"addonid": addon_id, "properties": ["version"]},
        "id": 1
    }
    try:
        response = json.loads(xbmc.executeJSONRPC(json.dumps(payload)))
        return response.get("result", {}).get("addon", {}).get("version")
    except Exception:
        return None


def load_catalog():
    if not os.path.exists(CONFIG_FILE):
        return [dict(item) for item in DEFAULT_CATALOG], False

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        repos = data.get("repositories")
        if not isinstance(repos, list) or len(repos) == 0:
            raise ValueError("La chiave 'repositories' deve essere una lista non vuota.")

        # repos.json can predate additions to DEFAULT_CATALOG. Merge the
        # built-in entries into it so an older saved catalog cannot hide new
        # repositories such as Vavoo; preserve user-added repositories and
        # metadata (for example the discovered add-on id).
        stored_by_key = {
            item.get("key"): item
            for item in repos
            if isinstance(item, dict) and item.get("key")
        }
        defaults_by_key = {item["key"]: item for item in DEFAULT_CATALOG}
        merged = [
            {**stored_by_key.get(key, {}), **dict(default)}
            for key, default in defaults_by_key.items()
        ]
        merged.extend(
            item for item in repos
            if isinstance(item, dict) and item.get("key") not in defaults_by_key
        )
        return merged, True
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore lettura repos.json: {exc}", xbmc.LOGERROR)
        xbmcgui.Dialog().notification(
            "Errore repos.json",
            "JSON non valido: uso la configurazione predefinita.",
            xbmcgui.NOTIFICATION_WARNING,
            4500
        )
        return [dict(item) for item in DEFAULT_CATALOG], False


def save_catalog(catalog):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"repositories": catalog}, f, indent=2, ensure_ascii=False)


def load_managed_addons():
    try:
        with open(MANAGED_ADDONS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        addons = data.get("addons", [])
        return addons if isinstance(addons, list) else []
    except FileNotFoundError:
        return []
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore lettura installazioni gestite: {exc}", xbmc.LOGERROR)
        return []


def save_managed_addons(addons):
    os.makedirs(ADDON_PROFILE, exist_ok=True)
    with open(MANAGED_ADDONS_FILE, "w", encoding="utf-8") as f:
        json.dump({"addons": addons}, f, indent=2, ensure_ascii=False)


def record_managed_addon(addon_id, name):
    if not addon_id or addon_id == "script.auto.repos":
        return
    addons = load_managed_addons()
    by_id = {item.get("id"): item for item in addons if isinstance(item, dict) and item.get("id")}
    by_id[addon_id] = {"id": addon_id, "name": name or addon_id}
    save_managed_addons(list(by_id.values()))


def slugify_key(name):
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or f"repo_{int(time.time())}"


def prompt_new_repo(dialog, catalog):
    name = dialog.input("1/4 - Nome del Repository", type=xbmcgui.INPUT_ALPHANUM).strip()
    if not name:
        dialog.notification("Annullato", "Nome repository obbligatorio.", xbmcgui.NOTIFICATION_INFO, 2500)
        return False

    url = dialog.input(
        "2/4 - URL del file .zip oppure della cartella repo",
        type=xbmcgui.INPUT_ALPHANUM
    ).strip()
    if not url:
        dialog.notification("Annullato", "URL obbligatorio.", xbmcgui.NOTIFICATION_INFO, 2500)
        return False

    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url

    desc = dialog.input(
        "3/4 - Descrizione breve (opzionale)",
        defaultt="Repository aggiunto manualmente",
        type=xbmcgui.INPUT_ALPHANUM
    ).strip() or "Repository aggiunto manualmente"

    addon_id = dialog.input(
        "4/4 - ID Add-on Video suggerito (opzionale, es. plugin.video.xyz)",
        type=xbmcgui.INPUT_ALPHANUM
    ).strip()

    is_direct_zip = url.lower().endswith(".zip")
    if is_direct_zip:
        direct_zip_url = url
        repo_dir = ""
        source_url = url.rsplit("/", 1)[0] + "/"
        zip_pattern = ""
    else:
        direct_zip_url = ""
        repo_dir = url if url.endswith("/") else url + "/"
        source_url = repo_dir
        zip_pattern = r'href=["\']([^"\']*\.zip)["\']'

    suggested = []
    if addon_id:
        suggested.append({
            "id": addon_id,
            "label": f"{name} ({addon_id})"
        })

    base_key = slugify_key(name)
    existing_keys = {item.get("key") for item in catalog}
    key = base_key
    counter = 2
    while key in existing_keys:
        key = f"{base_key}_{counter}"
        counter += 1

    new_entry = {
        "key": key,
        "name": name,
        "desc": desc,
        "source_url": source_url,
        "repo_dir": repo_dir,
        "zip_pattern": zip_pattern,
        "direct_zip_url": direct_zip_url,
        "suggested_addons": suggested
    }

    catalog.append(new_entry)
    try:
        save_catalog(catalog)
        dialog.notification("Salvato in repos.json", f"Aggiunto '{name}' al catalogo.", xbmcgui.NOTIFICATION_INFO, 3500)
        return True
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore salvataggio repos.json: {exc}", xbmc.LOGERROR)
        dialog.ok("Errore Salvataggio", f"Impossibile scrivere repos.json:\n{exc}")
        return False


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def download_file(url, dest_path, progress_callback=None):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp, open(dest_path, "wb") as out:
        total_bytes = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if progress_callback:
                percent = int(downloaded * 100 / total_bytes) if total_bytes else None
                progress_callback(percent, downloaded, total_bytes)


def add_file_sources(selected_repos):
    if os.path.exists(SOURCES_FILE):
        tree = ET.parse(SOURCES_FILE)
        root = tree.getroot()
    else:
        root = ET.Element("sources")
        tree = ET.ElementTree(root)

    files_node = root.find("files")
    if files_node is None:
        files_node = ET.SubElement(root, "files")
        default_node = ET.SubElement(files_node, "default")
        default_node.set("pathversion", "1")

    existing_paths = {
        p.text.rstrip("/") for p in files_node.findall("./source/path") if p.text
    }

    added = 0
    for repo in selected_repos:
        source_url = (repo.get("source_url") or "").strip()
        if not source_url:
            continue
        clean_url = source_url.rstrip("/")
        if clean_url not in existing_paths:
            src = ET.SubElement(files_node, "source")
            name_el = ET.SubElement(src, "name")
            name_el.text = repo.get("name", "Custom Repo")
            path_el = ET.SubElement(src, "path")
            path_el.set("pathversion", "1")
            path_el.text = source_url
            sharing_el = ET.SubElement(src, "allowsharing")
            sharing_el.text = "true"
            added += 1

    if added > 0:
        os.makedirs(os.path.dirname(SOURCES_FILE), exist_ok=True)
        tree.write(SOURCES_FILE, encoding="utf-8", xml_declaration=True)


def resolve_zip_url(repo):
    direct_url = (repo.get("direct_zip_url") or "").strip()
    if direct_url:
        return direct_url

    repo_dir = (repo.get("repo_dir") or "").strip()
    pattern = repo.get("zip_pattern") or r'href=["\']([^"\']*\.zip)["\']'
    if not repo_dir:
        raise RuntimeError(f"Nessun direct_zip_url o repo_dir per {repo.get('name')}")

    html = http_get(repo_dir)
    matches = re.findall(pattern, html, re.IGNORECASE)
    if not matches:
        raise RuntimeError(f"Nessuno ZIP trovato per {repo.get('name')}")

    zip_href = sorted(set(matches))[-1]
    return urllib.parse.urljoin(repo_dir, zip_href)


def inspect_remote_zip(repo, progress_callback=None):
    if progress_callback:
        progress_callback(0, "Ricerca del pacchetto ZIP...")
    zip_url = resolve_zip_url(repo)
    zip_filename = os.path.basename(urllib.parse.urlparse(zip_url).path) or f"{repo.get('key', 'repo')}.zip"

    os.makedirs(PACKAGES_PATH, exist_ok=True)
    local_zip = os.path.join(PACKAGES_PATH, zip_filename)

    def report_download(percent, downloaded, total_bytes):
        if not progress_callback:
            return
        if percent is None:
            detail = f"{downloaded / (1024 * 1024):.1f} MB scaricati"
        else:
            detail = f"Download ZIP: {percent}%"
        progress_callback(10 + (int(percent * 0.6) if percent is not None else 0), detail)

    download_file(zip_url, local_zip, report_download)
    if progress_callback:
        progress_callback(75, "Verifica del pacchetto ZIP...")

    addon_id = None
    remote_version = None
    with zipfile.ZipFile(local_zip, "r") as zf:
        for member in zf.namelist():
            if member.endswith("addon.xml") and member.count("/") == 1:
                xml_data = zf.read(member)
                addon_root = ET.fromstring(xml_data)
                addon_id = addon_root.attrib.get("id")
                remote_version = addon_root.attrib.get("version")
                try:
                    cache_icon_from_zip(zf, addon_root, member.split("/", 1)[0])
                except Exception as exc:
                    xbmc.log(f"[script.auto.repos] Icona non salvata per {addon_id}: {exc}", xbmc.LOGWARNING)
                break

    return local_zip, addon_id, remote_version


def remote_addon_icons(addon_ids):
    """Icon URLs Kodi cached from enabled repositories (Addons*.db, read-only)."""
    icons = {}
    wanted = [aid for aid in addon_ids if aid]
    if not wanted:
        return icons
    try:
        import glob
        import sqlite3
        dbs = glob.glob(os.path.join(DATABASE_PATH, "Addons*.db"))
        if not dbs:
            return icons
        db = max(dbs, key=lambda p: int(re.sub(r"\D", "", os.path.basename(p)) or 0))
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        try:
            marks = ",".join("?" * len(wanted))
            rows = conn.execute(
                f"SELECT addonID, version, metadata FROM addons WHERE addonID IN ({marks})", wanted
            ).fetchall()
        finally:
            conn.close()
        best = {}
        for addon_id, version, metadata in rows:
            try:
                meta = json.loads(metadata)
            except Exception:
                continue
            icon = meta.get("icon") or (meta.get("art") or {}).get("icon")
            if icon and parse_version_tuple(version) >= best.get(addon_id, (-1,)):
                best[addon_id] = parse_version_tuple(version)
                icons[addon_id] = icon
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Icone remote non disponibili: {exc}", xbmc.LOGWARNING)
    return icons


def custom_icon(value):
    """Logo set by hand in the catalog: URL or file name inside resources/."""
    value = (value or "").strip()
    if not value:
        return None
    if value.lower().startswith(("http://", "https://", "special://")):
        return value
    path = os.path.join(ADDON_PATH, "resources", value)
    return path if os.path.exists(path) else None


def addon_icon(addon_id, remote_icons=None, override=None):
    """Logo of an add-on: catalog override, installed copy, cached from its ZIP,
    Kodi repo index, wizard icon."""
    forced = custom_icon(override)
    if forced:
        return forced
    if addon_id:
        for name in ("icon.png", "resources/icon.png", "icon.jpg", "resources/icon.jpg"):
            path = os.path.join(ADDONS_PATH, addon_id, name)
            if os.path.exists(path):
                return path
        kodi_icon = xbmc.getInfoLabel(f"System.AddonIcon({addon_id})")
        if kodi_icon:
            return kodi_icon
        cached = os.path.join(ICON_CACHE, f"{addon_id}.png")
        if os.path.exists(cached):
            return cached
        if remote_icons and remote_icons.get(addon_id):
            return remote_icons[addon_id]
    return ICON


def cache_icon_from_zip(zf, addon_root, addon_dir):
    """Save the add-on logo contained in a downloaded ZIP to ICON_CACHE."""
    addon_id = addon_root.attrib.get("id")
    if not addon_id:
        return
    rel = addon_root.findtext(".//assets/icon") or "icon.png"
    member = f"{addon_dir}/{rel.strip()}"
    try:
        data = zf.read(member)
    except KeyError:
        return
    os.makedirs(ICON_CACHE, exist_ok=True)
    with open(os.path.join(ICON_CACHE, f"{addon_id}.png"), "wb") as out:
        out.write(data)


def make_item(label, label2="", icon=None):
    item = xbmcgui.ListItem(label=label, label2=label2, offscreen=True)
    item.setArt({"icon": icon or ICON, "thumb": icon or ICON})
    return item


def notify(heading, message, time_ms=3500):
    xbmcgui.Dialog().notification(heading, message, ICON, time_ms)


REPO_IDS_FILE = os.path.join(ADDON_PROFILE, "repo_addon_ids.json")


def load_repo_id_cache():
    try:
        with open(REPO_IDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_repo_id_cache(cache):
    try:
        os.makedirs(ADDON_PROFILE, exist_ok=True)
        with open(REPO_IDS_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Cache ID repository non salvata: {exc}", xbmc.LOGWARNING)


def check_repo_status(catalog):
    statuses = []
    id_cache = load_repo_id_cache()
    id_cache_changed = False
    bg = xbmcgui.DialogProgressBG()
    bg.create(ADDON_NAME, "Controllo aggiornamenti repository...")
    try:
        for index, repo in enumerate(catalog):
            name = repo.get("name", "Repo")
            bg.update(int(index * 100 / max(1, len(catalog))), ADDON_NAME, f"Controllo {name}...")
            # 1. Which add-on id does this repo install? Catalog, then cache, then its ZIP.
            known_id = repo.get("addon_id") or id_cache.get(repo.get("key", name))
            remote_ver, remote_checked = None, False
            if not known_id:
                try:
                    _, known_id, remote_ver = inspect_remote_zip(repo)
                    remote_checked = True
                except Exception as exc:
                    xbmc.log(f"[script.auto.repos] ZIP non verificabile per {name}: {exc}", xbmc.LOGWARNING)
            if known_id:
                repo["addon_id"] = known_id
                if id_cache.get(repo.get("key", name)) != known_id:
                    id_cache[repo.get("key", name)] = known_id
                    id_cache_changed = True

            # 2. Installed? 3. Newer version available?
            local_ver = get_installed_addon_version(known_id) if known_id else None
            has_update = False
            if not local_ver:
                status = f"[COLOR {C_NEW}]Nuovo[/COLOR]"
            else:
                try:
                    if not remote_checked:
                        _, _, remote_ver = inspect_remote_zip(repo)
                    if remote_ver and parse_version_tuple(remote_ver) > parse_version_tuple(local_ver):
                        has_update = True
                        status = f"[COLOR {C_UPDATE}]Aggiornamento {local_ver} → {remote_ver}[/COLOR]"
                    else:
                        status = f"[COLOR {C_OK}]Installato v{local_ver}[/COLOR]"
                except Exception:
                    status = f"[COLOR {C_MUTED}]Installato v{local_ver} (verifica non riuscita)[/COLOR]"

            statuses.append({
                "item": make_item(
                    f"[B]{name}[/B]",
                    f"{status}  [COLOR {C_MUTED}]·  {repo.get('desc', '')}[/COLOR]",
                    addon_icon(known_id, override=repo.get("icon"))
                ),
                "local_ver": local_ver,
                "has_update": has_update
            })
    finally:
        bg.close()
        if id_cache_changed:
            save_repo_id_cache(id_cache)
    return statuses


def extract_zip(local_zip, progress_callback=None):
    destination = os.path.realpath(ADDONS_PATH)
    with zipfile.ZipFile(local_zip, "r") as zf:
        members = zf.infolist()
        for member in members:
            target = os.path.realpath(os.path.join(destination, member.filename))
            if os.path.commonpath((destination, target)) != destination:
                raise RuntimeError(f"Percorso non consentito nello ZIP: {member.filename}")

        total_bytes = sum(member.file_size for member in members) or 1
        extracted_bytes = 0
        for index, member in enumerate(members, start=1):
            target = os.path.join(destination, member.filename)
            if member.is_dir():
                os.makedirs(target, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(member, "r") as source, open(target, "wb") as out:
                    while True:
                        chunk = source.read(256 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        extracted_bytes += len(chunk)
                        if progress_callback:
                            percent = int(extracted_bytes * 100 / total_bytes)
                            progress_callback(percent, member.filename)
            if progress_callback and member.file_size == 0:
                progress_callback(int(index * 100 / max(1, len(members))), member.filename)


def set_addon_enabled(addon_id, enabled):
    payload = {
        "jsonrpc": "2.0",
        "method": "Addons.SetAddonEnabled",
        "params": {"addonid": addon_id, "enabled": bool(enabled)},
        "id": 1
    }
    response = json.loads(xbmc.executeJSONRPC(json.dumps(payload)))
    if "error" in response:
        raise RuntimeError(response["error"].get("message", "Kodi non ha modificato lo stato dell'add-on."))
    return response.get("result") == "OK"


def enable_addon(addon_id):
    return set_addon_enabled(addon_id, True)


def ensure_addon_settings_file(addon_id):
    """Kodi writes userdata/addon_data/<id>/settings.xml only the first time an
    add-on saves a setting. Add-ons installed by extracting their ZIP never get
    it, and some (e.g. plugin.video.s4me) crash on first launch without it.
    Re-saving one setting with its current value makes Kodi write the file
    with all defaults."""
    try:
        addon = xbmcaddon.Addon(addon_id)
        addon_path = xbmcvfs.translatePath(addon.getAddonInfo("path"))
        profile = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
        user_settings = os.path.join(profile, "settings.xml")
        defaults = os.path.join(addon_path, "resources", "settings.xml")
        if os.path.exists(user_settings) or not os.path.exists(defaults):
            return
        setting_id = None
        for node in ET.parse(defaults).getroot().iter("setting"):
            if node.get("id") and node.get("type") not in (None, "lsep", "sep", "action"):
                setting_id = node.get("id")
                break
        if not setting_id:
            return
        addon.setSetting(setting_id, addon.getSetting(setting_id))
        if os.path.exists(user_settings):
            xbmc.log(f"[script.auto.repos] Creato settings.xml per {addon_id}", xbmc.LOGINFO)
        else:
            xbmc.log(f"[script.auto.repos] settings.xml non creato per {addon_id}", xbmc.LOGWARNING)
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Impostazioni iniziali non create per {addon_id}: {exc}", xbmc.LOGWARNING)


# Settings applied once after installing an add-on (ids from its settings.xml).
# The suffix lets this preset be refreshed once when its contents change.
ADDON_PRESET_VERSION = "2"
ADDON_PRESETS_FILE = os.path.join(ADDON_PROFILE, "addon_presets_applied.json")
ADDON_PRESETS = {
    "plugin.video.s4me": {
        "channel_language": "ita",  # Italian channels; other options use Stream4Me defaults
    },
}


def apply_addon_presets(addon_id):
    """Apply ADDON_PRESETS once per version, then keep later user changes."""
    presets = ADDON_PRESETS.get(addon_id)
    if not presets:
        return
    try:
        with open(ADDON_PRESETS_FILE, "r", encoding="utf-8") as f:
            applied = json.load(f)
    except (OSError, ValueError):
        applied = []
    preset_key = f"{addon_id}:{ADDON_PRESET_VERSION}"
    if preset_key in applied:
        return
    try:
        addon = xbmcaddon.Addon(addon_id)
        for setting_id, value in presets.items():
            addon.setSetting(setting_id, value)
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Impostazioni consigliate non applicate a {addon_id}: {exc}", xbmc.LOGWARNING)
        return
    applied = [key for key in applied if key != addon_id]
    applied.append(preset_key)
    try:
        os.makedirs(ADDON_PROFILE, exist_ok=True)
        with open(ADDON_PRESETS_FILE, "w", encoding="utf-8") as f:
            json.dump(applied, f)
    except OSError as exc:
        xbmc.log(f"[script.auto.repos] {ADDON_PRESETS_FILE} non salvato: {exc}", xbmc.LOGWARNING)
    xbmc.log(f"[script.auto.repos] Impostazioni consigliate applicate a {addon_id}", xbmc.LOGINFO)


def enable_addons_when_indexed(addon_ids, timeout_ms=15000, step_ms=500):
    """Kodi registers add-ons extracted by hand as DISABLED, and only after
    UpdateLocalAddons has indexed them. Retry until each one can be enabled."""
    pending = [aid for aid in dict.fromkeys(addon_ids) if aid]
    waited = 0
    while pending and waited <= timeout_ms:
        still_pending = []
        for addon_id in pending:
            try:
                enable_addon(addon_id)
                xbmc.log(f"[script.auto.repos] Abilitato {addon_id}", xbmc.LOGINFO)
            except Exception:
                still_pending.append(addon_id)
                continue
            ensure_addon_settings_file(addon_id)
            apply_addon_presets(addon_id)
        pending = still_pending
        if pending:
            xbmc.sleep(step_ms)
            waited += step_ms
    for addon_id in pending:
        xbmc.log(f"[script.auto.repos] Impossibile abilitare {addon_id} entro {timeout_ms} ms", xbmc.LOGERROR)
    return pending


def cleanup_managed_addons(dialog):
    candidates = {
        item["id"]: item
        for item in load_managed_addons()
        if isinstance(item, dict) and item.get("id")
    }
    catalog, _ = load_catalog()
    for repo in catalog:
        repo_addon_id = repo.get("addon_id")
        if repo_addon_id:
            candidates.setdefault(repo_addon_id, {"id": repo_addon_id, "name": repo.get("name", repo_addon_id)})
        for addon in repo.get("suggested_addons", []):
            addon_id = addon.get("id")
            if addon_id:
                candidates.setdefault(
                    addon_id,
                    {"id": addon_id, "name": addon.get("label", repo.get("name", addon_id))}
                )

    installed = []
    for item in candidates.values():
        addon_id = item.get("id")
        if addon_id and addon_id != "script.auto.repos" and get_installed_addon_version(addon_id):
            installed.append(item)

    if not installed:
        dialog.ok("Pulisci installazioni wizard", "Non ci sono add-on installati associati al wizard da rimuovere.")
        return

    labels = [f"{item.get('name', item['id'])} ({item['id']})" for item in installed]
    chosen = dialog.multiselect("Seleziona gli add-on del wizard da disinstallare", labels)
    if not chosen:
        return

    chosen_addons = [installed[index] for index in chosen]
    target_lines = "\n".join(f"- {item.get('name', item['id'])} ({item['id']})" for item in chosen_addons)
    if dialog.yesno(
        "Disinstalla tramite Kodi",
        f"Pulisci ha selezionato questi add-on associati al wizard:\n\n{target_lines}\n\n"
        "Kodi aprirà I miei add-on. Seleziona ogni voce qui sopra e premi Disinstalla."
    ):
        xbmc.executebuiltin("ActivateWindow(AddonBrowser,addons://user/)")


ITALIAN_LANGUAGE_ADDON = "resource.language.it_it"
ITALIAN_SETTINGS = [
    ("locale.language", ITALIAN_LANGUAGE_ADDON),
    ("locale.country", "Italia"),
    ("locale.audiolanguage", "Italian"),
    ("locale.subtitlelanguage", "Italian"),
    ("locale.keyboardlayouts", ["Italian QWERTY"]),
]


def set_kodi_setting(setting, value):
    payload = {
        "jsonrpc": "2.0",
        "method": "Settings.SetSettingValue",
        "params": {"setting": setting, "value": value},
        "id": 1
    }
    response = json.loads(xbmc.executeJSONRPC(json.dumps(payload)))
    if "error" in response:
        raise RuntimeError(response["error"].get("message", "errore sconosciuto"))


def configure_italian(dialog):
    if not dialog.yesno(
        "Configura Kodi in italiano",
        "Verranno impostati:\n"
        "• lingua dell'interfaccia e formati regionali italiani\n"
        "• audio e sottotitoli preferiti in italiano\n"
        "• tastiera italiana (QWERTY)"
    ):
        return

    if not xbmc.getCondVisibility(f"System.HasAddon({ITALIAN_LANGUAGE_ADDON})"):
        notify(ADDON_NAME, "Installazione del pacchetto lingua italiano...")
        xbmc.executebuiltin(f"InstallAddon({ITALIAN_LANGUAGE_ADDON})", True)
        waited = 0
        while not xbmc.getCondVisibility(f"System.HasAddon({ITALIAN_LANGUAGE_ADDON})") and waited < 90000:
            xbmc.sleep(500)
            waited += 500
        if not xbmc.getCondVisibility(f"System.HasAddon({ITALIAN_LANGUAGE_ADDON})"):
            dialog.ok(
                f"[COLOR {C_DANGER}]Lingua non installata[/COLOR]",
                "Non sono riuscito a installare il pacchetto lingua italiano.\n"
                "Controlla la connessione e che il repository ufficiale di Kodi sia abilitato."
            )
            return

    failed = []
    # Language last: changing it reloads the skin.
    for setting, value in ITALIAN_SETTINGS[1:] + ITALIAN_SETTINGS[:1]:
        try:
            set_kodi_setting(setting, value)
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Impostazione {setting} non applicata: {exc}", xbmc.LOGWARNING)
            failed.append(setting)

    if failed:
        dialog.ok(ADDON_NAME, "Kodi è in italiano, ma alcune impostazioni non sono state applicate:\n" + ", ".join(failed))
    else:
        notify("Kodi in italiano", "Configurazione completata.", 4000)


HOME_SECTIONS = [
    # (Estuary skin bool, label, icon, hidden by default)
    ("HomeMenuNoMovieButton", "Film", "DefaultMovies.png", False),
    ("HomeMenuNoTVShowButton", "Serie TV", "DefaultTVShows.png", False),
    ("HomeMenuNoMusicButton", "Musica", "DefaultMusicAlbums.png", True),
    ("HomeMenuNoMusicVideoButton", "Video musicali", "DefaultMusicVideos.png", True),
    ("HomeMenuNoTVButton", "TV", "DefaultTVShows.png", False),
    ("HomeMenuNoRadioButton", "Radio", "DefaultMusicSongs.png", True),
    ("HomeMenuNoProgramsButton", "Add-on", "DefaultAddon.png", False),
    ("HomeMenuNoPicturesButton", "Immagini", "DefaultPicture.png", True),
    ("HomeMenuNoVideosButton", "Video", "DefaultVideo.png", False),
    ("HomeMenuNoFavButton", "Preferiti", "DefaultFavourites.png", False),
    ("HomeMenuNoWeatherButton", "Meteo", "DefaultAddonWeather.png", False),
]


WEATHER_ADDON = "weather.openmeteo"
DEFAULT_WEATHER_CITY = "Mariano Comense"
# Fallback if the geocoding service is unreachable (values from Open-Meteo).
DEFAULT_WEATHER_LOCATION = {
    "name": "Mariano Comense", "admin1": "Lombardy", "country_code": "IT",
    "latitude": 45.69651, "longitude": 9.1818, "timezone": "Europe/Rome",
}


def get_kodi_setting(setting):
    payload = {"jsonrpc": "2.0", "method": "Settings.GetSettingValue", "params": {"setting": setting}, "id": 1}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(payload))).get("result", {}).get("value")
    except Exception:
        return None


def geocode_city(city):
    """First Italian match (or first match) from Open-Meteo's geocoding service."""
    url = ("https://geocoding-api.open-meteo.com/v1/search?count=10&language=it&format=json&name="
           + urllib.parse.quote(city))
    results = json.loads(http_get(url)).get("results") or []
    for item in results:
        if item.get("country_code") == "IT":
            return item
    return results[0] if results else None


MAX_WEATHER_LOCATIONS = 5  # Open-Meteo supports loc1..loc5


def setup_weather(dialog):
    """Install Open-Meteo and set up to 5 locations, the same way the add-on
    stores a location picked from its own search."""
    current = []
    if get_kodi_setting("weather.addon") == WEATHER_ADDON and xbmc.getCondVisibility(f"System.HasAddon({WEATHER_ADDON})"):
        try:
            addon = xbmcaddon.Addon(WEATHER_ADDON)
            current = [addon.getSetting(f"loc{i}") for i in range(1, MAX_WEATHER_LOCATIONS + 1)]
            current = [name.split(",")[0].strip() for name in current if name]
        except Exception:
            current = []
        if current and not dialog.yesno(
            "Meteo",
            "Località attuali:\n[B]" + ", ".join(current) + "[/B]\n\nVuoi modificarle?"
        ):
            return

    typed = dialog.input(
        f"Località per il meteo, separate da virgola (max {MAX_WEATHER_LOCATIONS})",
        defaultt=", ".join(current) or DEFAULT_WEATHER_CITY,
        type=xbmcgui.INPUT_ALPHANUM
    ).strip()
    cities = [c.strip() for c in typed.split(",") if c.strip()][:MAX_WEATHER_LOCATIONS]
    if not cities:
        return

    locations, not_found = [], []
    for city in cities:
        location = None
        try:
            location = geocode_city(city)
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Ricerca località meteo '{city}' non riuscita: {exc}", xbmc.LOGWARNING)
        if not location and city.lower() == DEFAULT_WEATHER_CITY.lower():
            location = DEFAULT_WEATHER_LOCATION
        if location:
            locations.append(location)
        else:
            not_found.append(city)

    if not locations:
        dialog.ok("Meteo", "Nessuna località trovata: " + ", ".join(not_found) +
                  "\nPuoi impostarle da Impostazioni → Servizi → Meteo.")
        return

    notify("Meteo", "Installazione di Open-Meteo...")
    if not install_and_wait(WEATHER_ADDON):
        dialog.ok(f"[COLOR {C_DANGER}]Meteo non installato[/COLOR]", "Non sono riuscito a installare Open-Meteo dal repository di Kodi.")
        return

    try:
        addon = xbmcaddon.Addon(WEATHER_ADDON)
        for slot in range(1, MAX_WEATHER_LOCATIONS + 1):
            if slot <= len(locations):
                loc = locations[slot - 1]
                addon.setSetting(f"loc{slot}", f'{loc["name"]}, {loc.get("admin1", "")}, {loc.get("country_code", "")}')
                addon.setSetting(f"loc{slot}lat", str(loc["latitude"]))
                addon.setSetting(f"loc{slot}lon", str(loc["longitude"]))
                addon.setSetting(f"loc{slot}tz", str(loc.get("timezone", "")))
            else:
                # Clear leftover slots, as Open-Meteo does when a location is removed.
                addon.setSetting(f"loc{slot}", "")
                addon.setSetting(f"loc{slot}lat", "0")
                addon.setSetting(f"loc{slot}lon", "0")
                addon.setSetting(f"loc{slot}tz", "")
        set_kodi_setting("weather.addon", WEATHER_ADDON)
        set_kodi_setting("weather.currentlocation", 1)
        xbmc.executebuiltin("Weather.Refresh")
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Configurazione meteo non riuscita: {exc}", xbmc.LOGERROR)
        dialog.ok(f"[COLOR {C_DANGER}]Meteo non configurato[/COLOR]", str(exc))
        return

    names = ", ".join(loc["name"] for loc in locations)
    if not_found:
        dialog.ok("Meteo", f"Impostate: [B]{names}[/B]\nNon trovate: " + ", ".join(not_found))
    else:
        notify("Meteo", f"Località impostate: {names}")


# Sections hidden by default before per-section tracking existed (v1.2.0).
LEGACY_HOME_DEFAULTS = {
    "HomeMenuNoMusicButton",
    "HomeMenuNoMusicVideoButton",
    "HomeMenuNoRadioButton",
    "HomeMenuNoWeatherButton",
}


def customize_home(dialog):
    if xbmc.getSkinDir() != "skin.estuary":
        dialog.ok(
            "Personalizza la home",
            "Questa funzione è disponibile solo con la skin predefinita Estuary.\n"
            f"Skin attuale: {xbmc.getSkinDir()}"
        )
        return

    # Each default is proposed once: sections added to the defaults later are
    # still pre-checked, without overriding choices made for the others.
    legacy_configured = xbmc.getCondVisibility("Skin.HasSetting(AutoReposHomeConfigured)")

    def already_proposed(setting):
        return xbmc.getCondVisibility(f"Skin.HasSetting(AutoReposProposed_{setting})") or (
            legacy_configured and setting in LEGACY_HOME_DEFAULTS
        )

    preselect = []
    for index, (setting, _, _, default_hidden) in enumerate(HOME_SECTIONS):
        hidden = xbmc.getCondVisibility(f"Skin.HasSetting({setting})")
        if hidden or (default_hidden and not already_proposed(setting)):
            preselect.append(index)

    chosen = dialog.multiselect(
        "Sezioni da NASCONDERE nella home",
        [make_item(f"[B]{label}[/B]", "", icon) for _, label, icon, _ in HOME_SECTIONS],
        preselect=preselect,
        useDetails=True
    )
    if chosen is None:
        return

    for index, (setting, _, _, default_hidden) in enumerate(HOME_SECTIONS):
        if index in chosen:
            xbmc.executebuiltin(f"Skin.SetBool({setting})")
        else:
            xbmc.executebuiltin(f"Skin.Reset({setting})")
        if default_hidden:
            xbmc.executebuiltin(f"Skin.SetBool(AutoReposProposed_{setting})")
    xbmc.executebuiltin("Skin.SetBool(AutoReposHomeConfigured)")

    weather_index = next(i for i, s in enumerate(HOME_SECTIONS) if s[0] == "HomeMenuNoWeatherButton")
    if weather_index not in chosen:
        # Weather stays visible on the home: make sure it actually shows something.
        setup_weather(dialog)
    notify("Home aggiornata", f"{len(chosen)} sezioni nascoste.")


def set_first_accepted(setting, values):
    """Set the first value Kodi accepts (option lists differ between versions)."""
    last_exc = None
    for value in values:
        try:
            set_kodi_setting(setting, value)
            return value
        except Exception as exc:
            last_exc = exc
    raise RuntimeError(f"{setting}: {last_exc}")


def _opt_unknown_sources(dialog):
    set_kodi_setting("addons.unknownsources", True)
    set_kodi_setting("addons.updatemode", 1)  # updates from any repository


def _opt_cache(dialog):
    set_kodi_setting("filecache.buffermode", 4)  # all network filesystems (default)
    set_first_accepted("filecache.memorysize", [128, 96, 64])
    set_first_accepted("filecache.readfactor", [1000, 800, 500])


def _opt_subtitles(dialog):
    set_kodi_setting("subtitles.languages", ["Italian", "English"])


def _opt_refresh_rate(dialog):
    set_kodi_setting("videoplayer.adjustrefreshrate", 2)  # on start/stop


def _opt_remote(dialog):
    password = dialog.input(
        "Password per il telecomando (utente: kodi)",
        type=xbmcgui.INPUT_ALPHANUM,
        option=xbmcgui.ALPHANUM_HIDE_INPUT
    ).strip()
    if not password:
        raise RuntimeError("password non inserita")
    # Credentials first, so Kodi does not prompt when the server starts.
    set_kodi_setting("services.webserverauthentication", True)
    set_kodi_setting("services.webserverusername", "kodi")
    set_kodi_setting("services.webserverpassword", password)
    set_kodi_setting("services.webserver", True)
    set_kodi_setting("services.zeroconf", True)
    set_kodi_setting("services.esenabled", True)
    set_kodi_setting("services.esallinterfaces", True)


def _opt_no_gui_sounds(dialog):
    set_kodi_setting("audiooutput.guisoundmode", 0)  # never


def _opt_screensaver(dialog):
    set_kodi_setting("screensaver.mode", "screensaver.xbmc.builtin.black")
    set_kodi_setting("screensaver.time", 10)


OPTIMIZATIONS = [
    # (label, description, icon, preselected, apply)
    ("Sorgenti sconosciute e aggiornamenti automatici",
     "Permette ZIP esterni e aggiorna gli add-on da tutti i repository",
     "DefaultAddonRepository.png", True, _opt_unknown_sources),
    ("Buffer di rete più grande",
     "128 MB di cache e lettura anticipata: meno blocchi in streaming",
     "DefaultNetwork.png", True, _opt_cache),
    ("Sottotitoli scaricati in italiano",
     "Cerca prima in italiano, poi in inglese",
     "DefaultSubtitles.png", True, _opt_subtitles),
    ("Adatta frequenza dello schermo al video",
     "Consigliato solo se Kodi è collegato a una TV (evita scatti a 24 fps)",
     "DefaultVideo.png", False, _opt_refresh_rate),
    ("Controllo da telefono (Kore / Yatse)",
     "Attiva server web e controllo remoto: ti chiederà una password",
     "DefaultNetwork.png", False, _opt_remote),
    ("Disattiva i suoni dei menu",
     "Niente clic a ogni movimento nell'interfaccia",
     "DefaultAudio.png", True, _opt_no_gui_sounds),
    ("Salvaschermo nero dopo 10 minuti",
     "Schermo nero invece della semplice attenuazione",
     "DefaultAddonScreensaver.png", True, _opt_screensaver),
]


OPENSUBTITLES_ADDON = "service.subtitles.opensubtitles-com"
ADDIC7ED_ADDON = "service.subtitles.rvm.addic7ed"


def install_and_wait(addon_id, timeout_ms=90000):
    """Install an add-on from the enabled repositories and wait until Kodi has it."""
    condition = f"System.HasAddon({addon_id})"
    if xbmc.getCondVisibility(condition):
        return True
    xbmc.executebuiltin(f"InstallAddon({addon_id})", True)
    waited = 0
    while not xbmc.getCondVisibility(condition) and waited < timeout_ms:
        xbmc.sleep(500)
        waited += 500
    return xbmc.getCondVisibility(condition)


def configure_subtitles(dialog):
    if not dialog.yesno(
        "Sottotitoli automatici",
        "Verranno installati e configurati:\n"
        "• [B]OpenSubtitles.com[/B]: film e serie, il più completo in italiano\n"
        "• [B]Addic7ed[/B]: ottimo per le serie TV, senza account\n\n"
        "Per OpenSubtitles serve un account gratuito su opensubtitles.com."
    ):
        return

    username = dialog.input("Utente OpenSubtitles.com (vuoto per saltare)", type=xbmcgui.INPUT_ALPHANUM).strip()
    password = ""
    if username:
        password = dialog.input(
            "Password OpenSubtitles.com",
            type=xbmcgui.INPUT_ALPHANUM,
            option=xbmcgui.ALPHANUM_HIDE_INPUT
        ).strip()

    results = []
    progress = xbmcgui.DialogProgress()
    progress.create("Sottotitoli automatici", "Installazione OpenSubtitles.com...")
    os_ok = install_and_wait(OPENSUBTITLES_ADDON)
    progress.update(50, "Installazione Addic7ed...")
    a7_ok = install_and_wait(ADDIC7ED_ADDON)
    progress.update(80, "Configurazione di Kodi...")

    if os_ok:
        results.append(f"[COLOR {C_OK}]✓[/COLOR] OpenSubtitles.com installato")
        if username and password:
            try:
                addon = xbmcaddon.Addon(OPENSUBTITLES_ADDON)
                addon.setSetting("OSuser", username)
                addon.setSetting("OSpass", password)
                results.append(f"[COLOR {C_OK}]✓[/COLOR] Account OpenSubtitles salvato")
            except Exception as exc:
                xbmc.log(f"[script.auto.repos] Credenziali OpenSubtitles non salvate: {exc}", xbmc.LOGWARNING)
                results.append(f"[COLOR {C_DANGER}]✗[/COLOR] Account OpenSubtitles non salvato")
        else:
            results.append(f"[COLOR {C_UPDATE}]![/COLOR] Account OpenSubtitles da inserire nelle impostazioni dell'add-on")
    else:
        results.append(f"[COLOR {C_DANGER}]✗[/COLOR] OpenSubtitles.com non installato")
    results.append(
        f"[COLOR {C_OK}]✓[/COLOR] Addic7ed installato" if a7_ok
        else f"[COLOR {C_DANGER}]✗[/COLOR] Addic7ed non installato"
    )

    default_service = OPENSUBTITLES_ADDON if os_ok else (ADDIC7ED_ADDON if a7_ok else None)
    kodi_settings = [("subtitles.languages", ["Italian", "English"]), ("subtitles.downloadfirst", True)]
    if default_service:
        kodi_settings += [("subtitles.movie", default_service), ("subtitles.tv", default_service)]
    failed = []
    for setting, value in kodi_settings:
        try:
            set_kodi_setting(setting, value)
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Impostazione {setting} non applicata: {exc}", xbmc.LOGWARNING)
            failed.append(setting)
    if failed:
        results.append(f"[COLOR {C_DANGER}]✗[/COLOR] Non applicate: {', '.join(failed)}")
    else:
        results.append(f"[COLOR {C_OK}]✓[/COLOR] Lingue: italiano, poi inglese · download automatico del primo risultato")

    progress.close()
    dialog.ok(
        "Sottotitoli automatici",
        "\n".join(results) + f"\n\n[COLOR {C_MUTED}]Durante la riproduzione: menu sottotitoli → Scarica.[/COLOR]"
    )


WLTV_ADDON = "plugin.video.wltvhelper"
IPTV_SIMPLE_ADDON = "pvr.iptvsimple"
WLTV_API = "https://tvchannels.worldtvlive.eu/tv"
WLTV_DTT_LIST = "_dtt_kodi"
WLTV_EPG_URL = "http://epg-guide.com/wltv.xz"
VAVOO_ITALY_EPG_URL = "https://epgshare01.online/epgshare01/epg_ripper_IT1.xml.gz"
VAVOO_ITALY_LIST_ID = "auto_vavoo_italy"
VAVOO_ITALY_LIST_NAME = "VAVOO Italia"
WLTV_USER_LIST_SETTING = "user_list_v1"


def install_wltv_vavoo_italy_list():
    """Register the bundled Vavoo Italy M3U as a WLTV user list, once.

    WLTV stores user lists as a zlib-compressed, base64-encoded JSON setting.
    Keep the list in this add-on's profile so its path remains stable across
    wizard updates, and don't replace an existing user-managed entry.
    """
    try:
        wltv = xbmcaddon.Addon(WLTV_ADDON)
        profile = xbmcvfs.translatePath(wltv.getAddonInfo("profile"))
        list_path = os.path.join(profile, "vavoo_italia.m3u")
        bundled_list = os.path.join(ADDON_PATH, "resources", "vavoo_italia_wltv.m3u")
        if not os.path.isfile(bundled_list):
            raise FileNotFoundError(f"Playlist non inclusa: {bundled_list}")

        encoded = wltv.getSetting(WLTV_USER_LIST_SETTING)
        if encoded:
            try:
                current = zlib.decompress(base64.b64decode(encoded)).decode("ascii")
                custom_lists = json.loads(current)
                if not isinstance(custom_lists, list):
                    raise ValueError("user_list_v1 non contiene una lista JSON")
            except Exception as exc:
                raise ValueError(f"Impossibile leggere le liste WLTV esistenti: {exc}")
        else:
            custom_lists = []

        for custom in custom_lists:
            if not isinstance(custom, dict):
                continue
            if custom.get("Id") == VAVOO_ITALY_LIST_ID:
                if not os.path.isfile(list_path):
                    os.makedirs(profile, exist_ok=True)
                    with open(bundled_list, "rb") as source, open(list_path, "wb") as target:
                        target.write(source.read())
                xbmc.log("[script.auto.repos] Lista VAVOO Italia già presente in WLTV", xbmc.LOGINFO)
                return True

        os.makedirs(profile, exist_ok=True)
        with open(bundled_list, "rb") as source, open(list_path, "wb") as target:
            target.write(source.read())

        m3u_list = {
            "Id": VAVOO_ITALY_LIST_ID,
            "Name": VAVOO_ITALY_LIST_NAME,
            "DisplayName": VAVOO_ITALY_LIST_NAME,
            "Enabled": True,
            "Tags": [],
            "List": list_path,
            "Epg": VAVOO_ITALY_EPG_URL,
            "Groups": [],
            "IsEmergency": False,
            "IsUserList": True,
            "IsPersonal": False,
            "IsValid": True
        }
        custom_lists.append({
            "Id": VAVOO_ITALY_LIST_ID,
            "Name": VAVOO_ITALY_LIST_NAME,
            "TypeOfList": 3,
            "Lists": [m3u_list]
        })
        payload = json.dumps(custom_lists, ensure_ascii=True, separators=(",", ":"))
        wltv.setSetting(
            WLTV_USER_LIST_SETTING,
            base64.b64encode(zlib.compress(payload.encode("ascii"), 9)).decode("ascii")
        )
        xbmc.log("[script.auto.repos] Importata in WLTV la lista VAVOO Italia con EPG", xbmc.LOGINFO)
        notify("World Live TV", "Aggiunta la User List VAVOO Italia con EPG.", 5000)
        return True
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Importazione VAVOO Italia in WLTV non riuscita: {exc}", xbmc.LOGERROR)
        notify("World Live TV", "Importazione VAVOO Italia non riuscita; dettagli in kodi.log.", 6000)
        return False


def _iptv_instance_id(profile):
    """Instance already named WLTV, else the first free instance number."""
    used = set()
    for name in os.listdir(profile) if os.path.isdir(profile) else []:
        match = re.match(r"instance-settings-(\d+)\.xml$", name)
        if not match:
            continue
        used.add(int(match.group(1)))
        try:
            root = ET.parse(os.path.join(profile, name)).getroot()
            for node in root.iter("setting"):
                if node.get("id") == "kodi_addon_instance_name" and (node.text or "").strip() == "WLTV":
                    return int(match.group(1))
        except Exception:
            pass
    instance_id = 1
    while instance_id in used:
        instance_id += 1
    return instance_id


def _has_wltv_iptv_instance():
    """Avoid replacing an IPTV Simple instance the user already configured."""
    try:
        simple = xbmcaddon.Addon(IPTV_SIMPLE_ADDON)
        profile = xbmcvfs.translatePath(simple.getAddonInfo("profile"))
        for filename in os.listdir(profile) if os.path.isdir(profile) else []:
            if not re.match(r"instance-settings-\d+\.xml$", filename):
                continue
            try:
                root = ET.parse(os.path.join(profile, filename)).getroot()
                if any(
                    node.get("id") == "kodi_addon_instance_name"
                    and (node.text or "").strip() == "WLTV"
                    for node in root.iter("setting")
                ):
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def _install_repo_dependency(repo, progress, percent):
    """Install and enable one catalog repository needed by the Vavoo list."""
    name = repo.get("name", repo.get("key", "Repository"))
    progress.update(percent, f"Controllo repository {name}...")
    local_zip, addon_id, remote_ver = inspect_remote_zip(repo)
    if not addon_id:
        raise RuntimeError(f"Non riesco a identificare il repository {name}.")
    local_ver = get_installed_addon_version(addon_id)
    if not local_ver or (remote_ver and parse_version_tuple(remote_ver) > parse_version_tuple(local_ver)):
        progress.update(percent + 5, f"Installazione repository {name}...")
        extract_zip(local_zip)
        xbmc.executebuiltin("UpdateLocalAddons")
        xbmc.sleep(1500)
    if not enable_addons_when_indexed([addon_id]):
        raise RuntimeError(f"Non riesco ad abilitare il repository {name}.")
    return addon_id


def ensure_vavoo_addon(progress):
    """Install VAVOO.TO and its repositories when the Vavoo WLTV list is chosen."""
    vavoo_addon = "plugin.video.vavooto"
    catalog, _ = load_catalog()
    repos_by_key = {repo.get("key"): repo for repo in catalog}
    vavoo_repo = repos_by_key.get("vavoo")
    if not vavoo_repo:
        raise RuntimeError("Nel catalogo manca il repository Vavoo.")
    vavoo_entry = next(
        (addon for addon in vavoo_repo.get("suggested_addons", []) if addon.get("id") == vavoo_addon),
        {}
    )
    required_addons = vavoo_entry.get("requires_addons", [])
    if (
        xbmc.getCondVisibility(f"System.HasAddon({vavoo_addon})")
        and all(xbmc.getCondVisibility(f"System.HasAddon({addon_id})") for addon_id in required_addons)
    ):
        return True

    ordered, seen = [], set()

    def add_repo(key):
        if key in seen:
            return
        repo = repos_by_key.get(key)
        if not repo:
            raise RuntimeError(f"Nel catalogo manca il repository richiesto: {key}.")
        seen.add(key)
        for dependency in repo.get("requires_repositories", []):
            add_repo(dependency)
        ordered.append(repo)

    add_repo("vavoo")
    for index, repo in enumerate(ordered):
        _install_repo_dependency(repo, progress, 10 + index * 20)

    progress.update(60, "Aggiornamento cataloghi VAVOO...")
    xbmc.executebuiltin("UpdateAddonRepos", True)
    deadline = time.monotonic() + 45
    monitor = xbmc.Monitor()
    expected = {vavoo_addon} | {
        addon_id for addon_id in required_addons
        if not xbmc.getCondVisibility(f"System.HasAddon({addon_id})")
    }
    while not monitor.abortRequested() and time.monotonic() < deadline:
        available = get_available_addon_ids()
        if expected.issubset(available | {
            addon_id for addon_id in expected
            if get_installed_addon_version(addon_id)
        }):
            break
        xbmc.sleep(1000)

    for index, addon_id in enumerate(required_addons):
        if xbmc.getCondVisibility(f"System.HasAddon({addon_id})"):
            continue
        progress.update(65 + int(index * 25 / max(1, len(required_addons))), f"Installazione dipendenza {addon_id}...")
        if get_installed_addon_version(addon_id):
            pending = enable_addons_when_indexed([addon_id])
            if not pending:
                continue
        if addon_id not in get_available_addon_ids():
            raise RuntimeError(f"Dipendenza non disponibile nei repository attivi: {addon_id}.")
        if not install_and_wait(addon_id, timeout_ms=120000):
            raise RuntimeError(f"Kodi non è riuscito a installare la dipendenza: {addon_id}.")

    progress.update(92, "Installazione VAVOO.TO...")
    if not install_and_wait(vavoo_addon, timeout_ms=180000):
        raise RuntimeError(
            "Kodi non è riuscito a installare VAVOO.TO dopo le sue dipendenze. Verifica il file kodi.log."
        )
    return True


def configure_live_tv(dialog):
    choice = dialog.select(
        "Scegli la lista per World Live TV",
        [
            "DTT · canali del digitale terrestre nella sezione TV di Kodi",
            "VAVOO Italia · lista dentro World Live TV (richiede VAVOO.TO)",
        ]
    )
    if choice < 0:
        return

    use_vavoo = choice == 1
    setup_title = "TV in diretta · VAVOO Italia" if use_vavoo else "TV in diretta · DTT"
    progress = xbmcgui.DialogProgress()
    progress.create(setup_title, "Installazione World Live TV...")
    wltv_ok = install_and_wait(WLTV_ADDON)
    if not wltv_ok:
        progress.close()
        dialog.ok(
            f"[COLOR {C_DANGER}]Installazione non riuscita[/COLOR]",
            "World Live TV non è installato. Controlla che il repository WorldLiveTV sia installato e abilitato."
        )
        return

    if use_vavoo:
        try:
            progress.update(10, "Installazione dipendenze VAVOO.TO...")
            ensure_vavoo_addon(progress)
            progress.update(90, "Importazione lista VAVOO Italia ed EPG...")
            if not install_wltv_vavoo_italy_list():
                raise RuntimeError("Non è stato possibile importare la lista in World Live TV.")
            xbmcaddon.Addon(WLTV_ADDON).setSetting("selected", VAVOO_ITALY_LIST_ID)
        except Exception as exc:
            progress.close()
            xbmc.log(f"[script.auto.repos] Configurazione VAVOO Italia non riuscita: {exc}", xbmc.LOGERROR)
            dialog.ok(
                f"[COLOR {C_DANGER}]Configurazione VAVOO non riuscita[/COLOR]",
                f"{exc}\n\nInstalla VAVOO.TO e riprova da TV in diretta."
            )
            return
        progress.close()
        dialog.ok(
            f"[COLOR {C_OK}]VAVOO Italia pronta[/COLOR]",
            "Lista ed EPG aggiunti a World Live TV. VAVOO.TO e le sue dipendenze sono installati automaticamente.\n\n"
            "Apri World Live TV per vedere i canali."
        )
        return

    progress.update(30, "Installazione InputStream Adaptive...")
    install_and_wait("inputstream.adaptive")
    progress.update(50, "Installazione PVR IPTV Simple Client...")
    simple_ok = install_and_wait(IPTV_SIMPLE_ADDON)
    if not simple_ok:
        progress.close()
        dialog.ok(
            f"[COLOR {C_DANGER}]Installazione non riuscita[/COLOR]",
            "PVR IPTV Simple Client non è installato. Controlla i repository abilitati."
        )
        return

    progress.update(70, "Impostazione lista DTT...")
    try:
        set_addon_enabled(IPTV_SIMPLE_ADDON, True)
        simple = xbmcaddon.Addon(IPTV_SIMPLE_ADDON)
        profile = xbmcvfs.translatePath(simple.getAddonInfo("profile"))
        os.makedirs(profile, exist_ok=True)
        instance_id = _iptv_instance_id(profile)

        # Same steps WLTV performs when a list is chosen from its own menu:
        # write the settings, then move them to a named PVR instance.
        simple.setSetting("m3uPathType", "1")  # remote URL
        simple.setSetting("m3uUrl", f"{WLTV_API}/{WLTV_DTT_LIST}/list.m3u8?")
        simple.setSetting("epgPathType", "1")  # remote URL
        simple.setSetting("epgUrl", WLTV_EPG_URL)
        simple.setSetting("logoFromEpg", "2")
        simple.setSetting("kodi_addon_instance_name", "WLTV")
        simple.setSetting("kodi_addon_instance_enabled", "true")

        base_file = os.path.join(profile, "settings.xml")
        instance_file = os.path.join(profile, f"instance-settings-{instance_id}.xml")
        if not xbmcvfs.copy(base_file, instance_file):
            raise RuntimeError("impossibile creare la configurazione dell'istanza")
        xbmcvfs.delete(base_file)

        xbmcaddon.Addon(WLTV_ADDON).setSetting("selected", WLTV_DTT_LIST)
    except Exception as exc:
        progress.close()
        xbmc.log(f"[script.auto.repos] Configurazione IPTV Simple non riuscita: {exc}", xbmc.LOGERROR)
        dialog.ok(f"[COLOR {C_DANGER}]Configurazione non riuscita[/COLOR]", str(exc))
        return

    progress.update(90, "Caricamento canali...")
    # Restart the PVR client so it reloads the instance with the new list.
    try:
        set_addon_enabled(IPTV_SIMPLE_ADDON, False)
        xbmc.sleep(1000)
        set_addon_enabled(IPTV_SIMPLE_ADDON, True)
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Riavvio IPTV Simple non riuscito: {exc}", xbmc.LOGWARNING)
    progress.close()

    dialog.ok(
        f"[COLOR {C_OK}]TV in diretta pronta[/COLOR]",
        "Lista [B]DTT[/B] di World Live TV impostata in IPTV Simple Client.\n"
        "Trovi i canali in [B]TV[/B] nella home; la guida programmi si carica dopo qualche minuto.\n\n"
        f"[COLOR {C_MUTED}]Per cambiare lista: riapri TV in diretta dal wizard.[/COLOR]"
    )


YOUTUBE_ADDON = "plugin.video.youtube"
YOUTUBE_PORT_SETTING = "kodion.http.port"
YOUTUBE_DEFAULT_PORT = 50152
# Tried in order; Windows reserves (Hyper-V/WSL/Docker) ranges that change between reboots.
YOUTUBE_PORT_CANDIDATES = [50152, 58152, 48152, 45152, 60152, 55152, 47152, 59152]


def _port_status(port):
    """'free', 'in_use' or 'forbidden' (WinError 10013 / EACCES: reserved by Windows)."""
    import errno
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", port))
        return "free"
    except OSError as exc:
        if getattr(exc, "winerror", None) == 10013 or exc.errno == errno.EACCES:
            return "forbidden"
        return "in_use"
    finally:
        sock.close()


def fix_youtube_port(silent=True):
    """YouTube's local playback server fails with 'WinError 10013' when its port
    falls in a range Windows has reserved. Move it to a usable port."""
    if not xbmc.getCondVisibility(f"System.HasAddon({YOUTUBE_ADDON})"):
        return None
    try:
        addon = xbmcaddon.Addon(YOUTUBE_ADDON)
        try:
            current = int(addon.getSetting(YOUTUBE_PORT_SETTING) or YOUTUBE_DEFAULT_PORT)
        except ValueError:
            current = YOUTUBE_DEFAULT_PORT
        if _port_status(current) != "forbidden":
            return None  # free, or already used by YouTube's own server
        new_port = next((p for p in YOUTUBE_PORT_CANDIDATES if p != current and _port_status(p) == "free"), None)
        if not new_port:
            xbmc.log(f"[script.auto.repos] Nessuna porta libera per YouTube (porta {current} riservata da Windows)", xbmc.LOGERROR)
            return None
        addon.setSetting(YOUTUBE_PORT_SETTING, str(new_port))
        xbmc.log(f"[script.auto.repos] YouTube: porta {current} riservata da Windows, impostata {new_port}", xbmc.LOGINFO)
        if not silent:
            notify("YouTube", f"Porta {current} bloccata da Windows: ora uso la {new_port}.", 5000)
        return new_port
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Correzione porta YouTube non riuscita: {exc}", xbmc.LOGWARNING)
        return None


def optimize_settings(dialog):
    chosen = dialog.multiselect(
        "Impostazioni consigliate da applicare",
        [
            make_item(f"[B]{label}[/B]", f"[COLOR {C_MUTED}]{desc}[/COLOR]", icon)
            for label, desc, icon, _, _ in OPTIMIZATIONS
        ],
        preselect=[i for i, opt in enumerate(OPTIMIZATIONS) if opt[3]],
        useDetails=True
    )
    if not chosen:
        return

    applied, failed = [], []
    for index in chosen:
        label, _, _, _, apply = OPTIMIZATIONS[index]
        try:
            apply(dialog)
            applied.append(label)
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Ottimizzazione '{label}' non applicata: {exc}", xbmc.LOGWARNING)
            failed.append(f"{label} ({exc})")

    lines = [f"[COLOR {C_OK}]✓[/COLOR] {label}" for label in applied]
    lines += [f"[COLOR {C_DANGER}]✗[/COLOR] {label}" for label in failed]
    dialog.ok("Impostazioni applicate" if not failed else "Impostazioni applicate in parte", "\n".join(lines))


def get_kodi_addon_versions():
    payload = {
        "jsonrpc": "2.0",
        "method": "Addons.GetAddons",
        "params": {"properties": ["version"]},
        "id": 1
    }
    versions = {}
    try:
        raw = xbmc.executeJSONRPC(json.dumps(payload))
        data = json.loads(raw)
        for item in data.get("result", {}).get("addons", []):
            aid = item.get("addonid")
            if aid:
                versions[aid] = item.get("version")
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore GetAddons: {exc}", xbmc.LOGERROR)
    return versions


def get_available_addon_ids():
    """Return add-ons offered by enabled repositories but not installed yet."""
    payload = {
        "jsonrpc": "2.0",
        "method": "Addons.GetAddons",
        "params": {"properties": ["version"], "installed": False},
        "id": 1
    }
    try:
        response = json.loads(xbmc.executeJSONRPC(json.dumps(payload)))
        return {
            addon.get("addonid")
            for addon in response.get("result", {}).get("addons", [])
            if addon.get("addonid")
        }
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore lettura add-on disponibili: {exc}", xbmc.LOGWARNING)
        return set()


def main():
    dialog = xbmcgui.Dialog()
    fix_youtube_port(silent=False)
    if xbmc.getSkinDir() == "skin.estuary":
        # The wizard does not set up games: keep Giochi off the home.
        xbmc.executebuiltin("Skin.SetBool(HomeMenuNoGamesButton)")
    for addon_id in ADDON_PRESETS:
        if get_installed_addon_version(addon_id):
            apply_addon_presets(addon_id)
    if get_installed_addon_version(WLTV_ADDON):
        selected_wltv_list = xbmcaddon.Addon(WLTV_ADDON).getSetting("selected")
        if selected_wltv_list == VAVOO_ITALY_LIST_ID:
            if get_installed_addon_version("plugin.video.vavooto"):
                install_wltv_vavoo_italy_list()
            else:
                configure_live_tv(dialog)
        elif not _has_wltv_iptv_instance():
            configure_live_tv(dialog)
    catalog, is_custom_json = load_catalog()

    menu = [
        make_item(
            f"[B][COLOR {C_ACCENT}]Installa o aggiorna repository[/COLOR][/B]",
            "Scegli i repository, poi gli add-on video consigliati",
            "DefaultAddonRepository.png"
        ),
        make_item(
            "[B]Configura Kodi in italiano[/B]",
            "Lingua, formati regionali, audio, sottotitoli e tastiera",
            "DefaultAddonLanguage.png"
        ),
        make_item(
            "[B]Personalizza la home[/B]",
            "Nascondi le sezioni che non usi (Musica, Radio, Meteo...)",
            "DefaultAddonSkin.png"
        ),
        make_item(
            "[B]Ottimizza impostazioni[/B]",
            "Buffer streaming, sottotitoli, telecomando, salvaschermo e altro",
            "DefaultAddonProgram.png"
        ),
        make_item(
            "[B]Sottotitoli automatici[/B]",
            "Installa e configura OpenSubtitles.com e Addic7ed in italiano",
            "DefaultAddonSubtitles.png"
        ),
        make_item(
            "[B]TV in diretta[/B]",
            "Scegli DTT per la sezione TV oppure VAVOO Italia dentro World Live TV",
            "DefaultAddonPVRClient.png"
        ),
    ]

    while True:
        choice = dialog.select(ADDON_NAME, menu, useDetails=True)
        if choice < 0:
            return
        if choice == 5:
            configure_live_tv(dialog)
            continue
        if choice == 4:
            configure_subtitles(dialog)
            continue
        if choice == 3:
            optimize_settings(dialog)
            continue
        if choice == 2:
            customize_home(dialog)
            continue
        if choice == 1:
            configure_italian(dialog)
            continue

        statuses = check_repo_status(catalog)
        selected_index = dialog.select(
            "Passo 1 di 2 · Scegli un repository (con le eventuali dipendenze)",
            [s["item"] for s in statuses],
            preselect=next(
                (i for i, status in enumerate(statuses) if not status["local_ver"] or status["has_update"]),
                0
            ),
            useDetails=True
        )
        if selected_index < 0:
            continue
        selected_repos = []
        selected_keys = set()
        repo = catalog[selected_index]
        for dependency_key in repo.get("requires_repositories", []):
            dependency_repo = next(
                (item for item in catalog if item.get("key") == dependency_key),
                None
            )
            if dependency_repo and dependency_key not in selected_keys:
                selected_repos.append(dependency_repo)
                selected_keys.add(dependency_key)
        if repo.get("key") not in selected_keys:
            selected_repos.append(repo)
            selected_keys.add(repo.get("key"))
        break

    progress = xbmcgui.DialogProgress()
    progress.create(f"{ADDON_NAME} · Installazione repository", "Preparazione...")

    total = len(selected_repos)

    def update_repo_progress(repo_index, percent, message):
        overall = int(((repo_index + percent / 100.0) / max(1, total)) * 85)
        progress.update(overall, message)

    try:
        add_file_sources(selected_repos)
    except Exception as exc:
        xbmc.log(f"[script.auto.repos] Errore sources.xml: {exc}", xbmc.LOGERROR)

    installed_repos = []
    updated_count = 0
    skipped_uptodate = 0
    errors = []
    catalog_changed = False
    to_enable = []

    for idx, repo in enumerate(selected_repos):
        if progress.iscanceled():
            break
        repo_name = repo.get("name", f"Repo {idx + 1}")
        update_repo_progress(idx, 0, f"Controllo {repo_name} ({idx + 1}/{total})...")
        try:
            local_zip, addon_id, remote_ver = inspect_remote_zip(
                repo,
                lambda percent, message: update_repo_progress(
                    idx, min(79, percent), f"{repo_name}: {message}"
                )
            )
            if addon_id and repo.get("addon_id") != addon_id:
                repo["addon_id"] = addon_id
                catalog_changed = True

            local_ver = get_installed_addon_version(addon_id)
            if local_ver and remote_ver and parse_version_tuple(remote_ver) <= parse_version_tuple(local_ver):
                skipped_uptodate += 1
                installed_repos.append(repo)
                if addon_id:
                    to_enable.append(addon_id)
                update_repo_progress(idx, 100, f"{repo_name}: già aggiornato.")
                continue

            progress.update(
                int(((idx + 0.8) / max(1, total)) * 85),
                f"Installazione repository {repo_name}..."
            )
            extract_zip(
                local_zip,
                lambda percent, filename: update_repo_progress(
                    idx, 80 + int(percent * 0.19),
                    f"Installazione {repo_name}: {os.path.basename(filename)} ({percent}%)"
                )
            )
            installed_repos.append(repo)
            if local_ver:
                updated_count += 1
            if addon_id:
                # Not indexed yet: enabled after UpdateLocalAddons below.
                to_enable.append(addon_id)
            if addon_id and not local_ver:
                try:
                    record_managed_addon(addon_id, repo_name)
                except Exception as exc:
                    xbmc.log(f"[script.auto.repos] Errore registrazione add-on gestito {addon_id}: {exc}", xbmc.LOGERROR)
            update_repo_progress(idx, 100, f"{repo_name}: installato.")
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Errore su {repo_name}: {exc}", xbmc.LOGERROR)
            errors.append(repo_name)

    if catalog_changed and is_custom_json:
        try:
            save_catalog(catalog)
        except Exception:
            pass

    progress.update(88, "Aggiornamento cataloghi Kodi...")
    xbmc.executebuiltin("UpdateLocalAddons")
    xbmc.sleep(1500)
    progress.update(91, "Abilitazione repository...")
    not_enabled = enable_addons_when_indexed(to_enable)
    if not_enabled:
        errors.extend(not_enabled)
    progress.update(94, "Aggiornamento repository Kodi...")
    expected_addon_ids = {
        addon.get("id")
        for repo in installed_repos
        for addon in repo.get("suggested_addons", [])
        if addon.get("id") and get_installed_addon_version(addon.get("id")) is None
    }
    expected_addon_ids.update(
        dependency_id
        for repo in installed_repos
        for addon in repo.get("suggested_addons", [])
        for dependency_id in addon.get("requires_addons", [])
        if get_installed_addon_version(dependency_id) is None
    )
    xbmc.executebuiltin("UpdateAddonRepos", True)
    available_addon_ids = set()
    if expected_addon_ids:
        repo_deadline = time.monotonic() + 45
        while not xbmc.Monitor().abortRequested() and time.monotonic() < repo_deadline:
            available_addon_ids = get_available_addon_ids()
            if expected_addon_ids.issubset(available_addon_ids):
                break
            elapsed = int(45 - max(0, repo_deadline - time.monotonic()))
            progress.update(94 + min(4, int(elapsed * 4 / 45)),
                            "Attendo che Kodi carichi gli add-on dai repository...")
            xbmc.sleep(1000)
    else:
        xbmc.sleep(1500)
    progress.update(100, "Controllo repository completato.")
    xbmc.sleep(700)
    progress.close()

    if errors:
        dialog.ok(
            f"[COLOR {C_DANGER}]Alcuni passaggi non sono riusciti[/COLOR]",
            "Problemi con: [B]" + ", ".join(errors) + "[/B]\n"
            f"[COLOR {C_MUTED}]Le sorgenti sono state salvate comunque in Gestione File. "
            "Dettagli nel file kodi.log.[/COLOR]"
        )

    kodi_versions = get_kodi_addon_versions()
    suggestions = []
    preselected_addons = []

    for repo in installed_repos:
        repo_name = repo.get("name", "Repo")
        for addon in repo.get("suggested_addons", []):
            addon_id = addon.get("id")
            if not addon_id:
                continue

            is_installed = xbmc.getCondVisibility(f"System.HasAddon({addon_id})")
            if not is_installed:
                idx_pos = len(suggestions)
                suggestions.append({
                    "repo_name": repo_name,
                    "id": addon_id,
                    "name": addon.get("label", addon_id),
                    "icon": addon.get("icon"),
                    "requires_addons": list(addon.get("requires_addons", [])),
                    "status": f"[COLOR {C_NEW}]Da installare[/COLOR]",
                    "managed": get_installed_addon_version(addon_id) is None
                })
                preselected_addons.append(idx_pos)
            else:
                current_ver = kodi_versions.get(addon_id) or get_installed_addon_version(addon_id)
                target_ver = addon.get("version")
                if current_ver and target_ver and parse_version_tuple(target_ver) > parse_version_tuple(current_ver):
                    idx_pos = len(suggestions)
                    suggestions.append({
                        "repo_name": repo_name,
                        "id": addon_id,
                        "name": addon.get("label", addon_id),
                        "icon": addon.get("icon"),
                        "requires_addons": list(addon.get("requires_addons", [])),
                        "status": f"[COLOR {C_UPDATE}]Aggiornamento {current_ver} → {target_ver}[/COLOR]",
                        "managed": False
                    })
                    preselected_addons.append(idx_pos)

    new_count = len(installed_repos) - updated_count - skipped_uptodate
    summary = (
        f"[COLOR {C_NEW}]●[/COLOR] Nuovi: [B]{new_count}[/B]    "
        f"[COLOR {C_UPDATE}]●[/COLOR] Aggiornati: [B]{updated_count}[/B]    "
        f"[COLOR {C_OK}]●[/COLOR] Già aggiornati: [B]{skipped_uptodate}[/B]"
    )

    if not suggestions:
        dialog.ok(
            f"[COLOR {C_OK}]Tutto aggiornato[/COLOR]",
            f"{summary}\n\n[COLOR {C_MUTED}]Nessun add-on video da installare o aggiornare.[/COLOR]"
        )
        return

    remote_icons = remote_addon_icons([s["id"] for s in suggestions])
    chosen_addon_indices = dialog.multiselect(
        "Passo 2 di 2 · Add-on video da installare o aggiornare",
        [
            make_item(
                f"[B]{s['name']}[/B]",
                f"{s['status']}  [COLOR {C_MUTED}]·  da {s['repo_name']}  ·  {s['id']}[/COLOR]",
                addon_icon(s["id"], remote_icons, s.get("icon"))
            )
            for s in suggestions
        ],
        preselect=preselected_addons,
        useDetails=True
    )

    if not chosen_addon_indices:
        dialog.ok(ADDON_NAME, f"{summary}\n\n[COLOR {C_MUTED}]Nessun add-on video modificato.[/COLOR]")
        return

    total_chosen = len(chosen_addon_indices)
    installed_names = []
    failed_names = []
    install_progress = xbmcgui.DialogProgressBG()
    install_progress.create(ADDON_NAME, "Preparazione installazione add-on...")
    monitor = xbmc.Monitor()

    for position, idx in enumerate(chosen_addon_indices, start=1):
        target = suggestions[idx]
        addon_id = target["id"]
        addon_name = target["name"]
        install_progress.update(
            int((position - 1) * 100 / max(1, total_chosen)),
            ADDON_NAME,
            f"Installazione {position}/{total_chosen}: {addon_name}"
        )
        notify(f"Add-on {position} di {total_chosen}", f"Kodi installa {addon_name}...", 4000)

        try:
            if addon_id not in available_addon_ids and get_installed_addon_version(addon_id) is None:
                failed_names.append(f"{addon_name} (non trovato nei repository Kodi)")
                xbmc.log(
                    f"[script.auto.repos] Add-on non disponibile nell'indice dei repository: {addon_id}",
                    xbmc.LOGERROR
                )
                continue

            dependencies_ready = True
            for dependency_id in target.get("requires_addons", []):
                if xbmc.getCondVisibility(f"System.HasAddon({dependency_id})"):
                    continue
                if get_installed_addon_version(dependency_id):
                    pending = enable_addons_when_indexed([dependency_id])
                    if not pending and xbmc.getCondVisibility(f"System.HasAddon({dependency_id})"):
                        continue
                if dependency_id not in available_addon_ids:
                    failed_names.append(f"{addon_name} (dipendenza non trovata: {dependency_id})")
                    xbmc.log(
                        f"[script.auto.repos] Dipendenza non disponibile per {addon_id}: {dependency_id}",
                        xbmc.LOGERROR
                    )
                    dependencies_ready = False
                    break
                install_progress.update(
                    int((position - 1) * 100 / max(1, total_chosen)),
                    ADDON_NAME,
                    f"Installazione dipendenza di {addon_name}: {dependency_id}"
                )
                if not install_and_wait(dependency_id, timeout_ms=120000):
                    failed_names.append(f"{addon_name} (errore dipendenza: {dependency_id})")
                    xbmc.log(
                        f"[script.auto.repos] Installazione dipendenza non confermata: {dependency_id} per {addon_id}",
                        xbmc.LOGERROR
                    )
                    dependencies_ready = False
                    break
            if not dependencies_ready:
                continue

            target_version = target.get("version")
            current_version = get_installed_addon_version(addon_id)
            if current_version and xbmc.getCondVisibility(f"System.HasAddon({addon_id})") and (
                not target_version
                or parse_version_tuple(current_version) >= parse_version_tuple(target_version)
            ):
                installed_names.append(addon_name)
                apply_addon_presets(addon_id)
                if target.get("managed"):
                    try:
                        record_managed_addon(addon_id, addon_name)
                    except Exception as exc:
                        xbmc.log(
                            f"[script.auto.repos] Errore registrazione add-on gestito {addon_id}: {exc}",
                            xbmc.LOGERROR
                        )
                install_progress.update(
                    int(position * 100 / max(1, total_chosen)),
                    ADDON_NAME,
                    f"{addon_name}: già installato."
                )
                continue

            # Kodi queues InstallAddon asynchronously unless wait=True. Blocking
            # here prevents the next selected add-on from starting while this
            # installation (or its dependencies) is still running.
            xbmc.executebuiltin(f"InstallAddon({addon_id})", True)
            deadline = time.monotonic() + 180
            while not monitor.abortRequested() and time.monotonic() < deadline:
                current_version = get_installed_addon_version(addon_id)
                version_ready = bool(current_version) and (
                    not target_version
                    or parse_version_tuple(current_version) >= parse_version_tuple(target_version)
                )
                if version_ready:
                    installed_names.append(addon_name)
                    apply_addon_presets(addon_id)
                    if addon_id == WLTV_ADDON:
                        configure_live_tv(dialog)
                    if target.get("managed"):
                        try:
                            record_managed_addon(addon_id, addon_name)
                        except Exception as exc:
                            xbmc.log(
                                f"[script.auto.repos] Errore registrazione add-on gestito {addon_id}: {exc}",
                                xbmc.LOGERROR
                            )
                    break
                xbmc.sleep(500)
            else:
                failed_names.append(addon_name)
                xbmc.log(
                    f"[script.auto.repos] Installazione non confermata entro 180 secondi: {addon_id}",
                    xbmc.LOGERROR
                )
        except Exception as exc:
            failed_names.append(addon_name)
            xbmc.log(f"[script.auto.repos] Errore installazione {addon_id}: {exc}", xbmc.LOGERROR)

    install_progress.close()
    result_lines = []
    if installed_names:
        result_lines.append("Installati: " + ", ".join(installed_names))
    if failed_names:
        result_lines.append("Non confermati: " + ", ".join(failed_names))
        result_lines.append("Controlla le finestre di conferma di Kodi e il file kodi.log.")
    dialog.ok(ADDON_NAME, "\n\n".join(result_lines) or "Nessun add-on installato.")


if __name__ == "__main__":
    main()
