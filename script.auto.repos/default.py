import os
import re
import time
import json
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
            {"id": "plugin.video.worldlivetv", "label": "WorldLiveTV (Canali TV Live Italia e Mondo)"}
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
        "key": "dregs",
        "name": "Dregs",
        "desc": "Repository all-in-one internazionale (Real-Debrid / Trakt)",
        "source_url": "https://dregs1.github.io/",
        "repo_dir": "https://dregs1.github.io/",
        "zip_pattern": r'href=["\']([^"\']*repository\.dregs[^"\']*\.zip)["\']',
        "direct_zip_url": "",
        "suggested_addons": [
            {"id": "plugin.video.dregs", "label": "Dregs AIO (Film, Serie, Documentari e Live)"},
            {"id": "plugin.video.seren", "label": "Seren (Streaming ad alte prestazioni per account Debrid)"}
        ]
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
    if not os.path.exists(xml_path):
        return None
    try:
        root = ET.parse(xml_path).getroot()
        return root.attrib.get("version")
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
        return repos, True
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
                break

    return local_zip, addon_id, remote_version


def check_repo_status(catalog):
    statuses = []
    for repo in catalog:
        known_id = repo.get("addon_id")
        local_ver = get_installed_addon_version(known_id) if known_id else None

        badge = ""
        if local_ver:
            try:
                _, _, remote_ver = inspect_remote_zip(repo)
                if remote_ver and parse_version_tuple(remote_ver) > parse_version_tuple(local_ver):
                    badge = f"[COLOR lime][AGG. {local_ver} -> {remote_ver}][/COLOR] "
                else:
                    badge = f"[COLOR gray][OK v{local_ver}][/COLOR] "
            except Exception:
                badge = f"[COLOR gray][v{local_ver}][/COLOR] "

        label = f"{badge}[B]{repo.get('name', 'Repo')}[/B] - {repo.get('desc', '')}"
        statuses.append({
            "label": label,
            "local_ver": local_ver,
            "has_update": "[AGG." in badge
        })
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
        dialog.ok("Pulisci installazioni wizard", "Non ci sono add-on installati e registrati dal wizard da disattivare.")
        return

    labels = [f"{item.get('name', item['id'])} ({item['id']})" for item in installed]
    chosen = dialog.multiselect("Disattiva add-on installati dal wizard", labels)
    if not chosen:
        return

    chosen_addons = [installed[index] for index in chosen]
    names = "\n".join(item.get("name", item["id"]) for item in chosen_addons)
    if not dialog.yesno("Conferma pulizia", f"Kodi disattiverà questi add-on, senza disinstallarli:\n\n{names}"):
        return

    progress = xbmcgui.DialogProgress()
    progress.create("Pulisci installazioni wizard", "Avvio...")
    errors = []
    total = len(chosen_addons)
    for index, item in enumerate(chosen_addons, start=1):
        name = item.get("name", item["id"])
        progress.update(int((index - 1) * 100 / total), f"Disattivazione {name} ({index}/{total})...")
        try:
            set_addon_enabled(item["id"], False)
        except Exception as exc:
            xbmc.log(f"[script.auto.repos] Errore disattivazione {item['id']}: {exc}", xbmc.LOGERROR)
            errors.append(item["id"])

    progress.update(100, "Pulizia completata.")
    xbmc.sleep(500)
    progress.close()
    if errors:
        dialog.ok("Pulizia parziale", f"Kodi non ha disattivato: {', '.join(errors)}")
    else:
        dialog.ok("Pulizia completata", f"Disattivati {total} add-on registrati dal wizard.")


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


def main():
    dialog = xbmcgui.Dialog()
    catalog, is_custom_json = load_catalog()

    while True:
        statuses = check_repo_status(catalog)
        repo_options = [
            "[COLOR red][B][P] Pulisci add-on installati dal wizard...[/B][/COLOR]",
            "[COLOR yellow][B][+] Aggiungi nuovo repository al volo...[/B][/COLOR]"
        ] + [s["label"] for s in statuses]

        selected_indices = dialog.multiselect(
            "1/2 - Seleziona Repository da installare o aggiornare",
            repo_options,
            preselect=list(range(2, len(repo_options)))
        )

        if not selected_indices:
            dialog.notification("Wizard Annullato", "Nessun repository selezionato.", xbmcgui.NOTIFICATION_INFO, 3000)
            return

        if 0 in selected_indices:
            cleanup_managed_addons(dialog)
            return

        if 1 in selected_indices:
            if prompt_new_repo(dialog, catalog):
                is_custom_json = True
            continue

        selected_repos = [catalog[i - 2] for i in selected_indices if i >= 2]
        if not selected_repos:
            return
        break

    progress = xbmcgui.DialogProgress()
    progress.create("Controllo e Installazione Repository", "Aggiornamento Gestione File...")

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
                    enable_addon(addon_id)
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
                enable_addon(addon_id)
                if not local_ver:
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
    progress.update(94, "Aggiornamento repository Kodi...")
    xbmc.executebuiltin("UpdateAddonRepos")
    xbmc.sleep(3000)
    progress.update(100, "Controllo repository completato.")
    xbmc.sleep(700)
    progress.close()

    if errors:
        dialog.ok(
            "Attenzione",
            f"Alcuni repository hanno riscontrato errori: {', '.join(errors)}.\nLe sorgenti sono comunque state salvate in Gestione File."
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
                    "label": f"[{repo_name}] {addon.get('label', addon_id)}",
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
                        "label": f"[COLOR lime][AGG. {current_ver} -> {target_ver}][/COLOR] [{repo_name}] {addon.get('label', addon_id)}",
                        "managed": False
                    })
                    preselected_addons.append(idx_pos)

    if not suggestions:
        dialog.ok(
            "Tutto Aggiornato",
            f"Controllo completato ({updated_count} repo aggiornati, {skipped_uptodate} già all'ultima versione).\nNessun nuovo add-on o aggiornamento da installare."
        )
        return

    chosen_addon_indices = dialog.multiselect(
        "2/2 - Add-on Video da installare o aggiornare",
        [s["label"] for s in suggestions],
        preselect=preselected_addons
    )

    if not chosen_addon_indices:
        dialog.ok("Completato", "Operazione terminata senza modifiche agli add-on video.")
        return

    total_chosen = len(chosen_addon_indices)
    for position, idx in enumerate(chosen_addon_indices, start=1):
        target = suggestions[idx]
        dialog.notification(
            f"Add-on {position}/{total_chosen}",
            f"Avvio installazione: {target['label']}",
            xbmcgui.NOTIFICATION_INFO,
            4000
        )
        xbmc.executebuiltin(f"InstallAddon({target['id']})")
        if target.get("managed"):
            try:
                record_managed_addon(target["id"], target["label"])
            except Exception as exc:
                xbmc.log(f"[script.auto.repos] Errore registrazione add-on gestito {target['id']}: {exc}", xbmc.LOGERROR)
        xbmc.sleep(900)

    dialog.notification(
        "Operazione Avviata",
        f"Avviata installazione/aggiornamento per {len(chosen_addon_indices)} add-on video.",
        xbmcgui.NOTIFICATION_INFO,
        4000
    )


if __name__ == "__main__":
    main()
