import os
import re
import hashlib
import zipfile
import argparse
import xml.etree.ElementTree as ET

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
ADDON_DIRS = ["repository.auto.repos", "script.auto.repos"]
EXCLUDED_NAMES = {"__pycache__", ".git", ".DS_Store", "Thumbs.db"}


def get_addon_metadata(addon_folder):
    xml_path = os.path.join(ROOT_DIR, addon_folder, "addon.xml")
    tree = ET.parse(xml_path)
    root = tree.getroot()
    addon_id = root.attrib["id"]
    version = root.attrib["version"]
    raw_xml = ET.tostring(root, encoding="unicode")
    return addon_id, version, raw_xml.strip()


def replace_base_url(content, base_url):
    if not base_url:
        return content
    clean_base = base_url.rstrip("/") + "/"
    return re.sub(
        r"https://(?:raw\.githubusercontent\.com/TUO-USERNAME/TUO-REPO/gh-pages/|TUO-USERNAME\.github\.io/TUO-REPO/)",
        clean_base,
        content
    )


def build_zip_for_addon(addon_folder, addon_id, version, base_url):
    src_dir = os.path.join(ROOT_DIR, addon_folder)
    zip_name = f"{addon_id}-{version}.zip"
    zip_path = os.path.join(src_dir, zip_name)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for current_root, dirs, files in os.walk(src_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_NAMES]
            for filename in sorted(files):
                if filename in EXCLUDED_NAMES or filename.endswith(".zip") or filename.endswith(".py[cod]"):
                    continue
                full_path = os.path.join(current_root, filename)
                rel_path = os.path.relpath(full_path, ROOT_DIR).replace("\\", "/")

                if filename == "addon.xml" and base_url:
                    with open(full_path, "r", encoding="utf-8") as f:
                        patched = replace_base_url(f.read(), base_url)
                    zf.writestr(rel_path, patched.encode("utf-8"))
                else:
                    zf.write(full_path, rel_path)

    print(f"Creato pacchetto: {addon_folder}/{zip_name}")


def main():
    parser = argparse.ArgumentParser(description="Genera ZIP, addons.xml e addons.xml.md5 per repository Kodi.")
    parser.add_argument(
        "--base-url",
        default="",
        help="URL base GitHub Pages (es. https://utente.github.io/mio-repo/)"
    )
    args = parser.parse_args()

    addons_xml_entries = []

    for folder in ADDON_DIRS:
        addon_id, version, raw_xml = get_addon_metadata(folder)
        if args.base_url:
            raw_xml = replace_base_url(raw_xml, args.base_url)

        build_zip_for_addon(folder, addon_id, version, args.base_url)
        addons_xml_entries.append(raw_xml)

    addons_xml_content = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n'
    addons_xml_content += "\n".join(addons_xml_entries)
    addons_xml_content += "\n</addons>\n"

    addons_xml_path = os.path.join(ROOT_DIR, "addons.xml")
    with open(addons_xml_path, "w", encoding="utf-8") as f:
        f.write(addons_xml_content)

    md5_hash = hashlib.md5(addons_xml_content.encode("utf-8")).hexdigest()
    md5_path = os.path.join(ROOT_DIR, "addons.xml.md5")
    with open(md5_path, "w", encoding="utf-8") as f:
        f.write(md5_hash)

    print("Generati addons.xml e addons.xml.md5")


if __name__ == "__main__":
    main()
