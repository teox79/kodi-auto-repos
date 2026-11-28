#!/usr/bin/env bash
# Reset Kodi on Windows from Git Bash by moving its data folder to a backup.
set -euo pipefail

usage() {
  cat <<'EOF'
Uso:
  bash scripts/reset_kodi.sh
  bash scripts/reset_kodi.sh --portable-data "C:\\percorso\\Kodi\\portable_data"

Lo script sposta i dati di Kodi in una cartella di backup con data e ora.
Al successivo avvio Kodi ricrea un profilo pulito. Non elimina il backup.
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then usage; exit 0; fi

portable_data=""
if [[ "${1:-}" == "--portable-data" && -n "${2:-}" && $# -eq 2 ]]; then
  portable_data="$(cygpath -u "$2")"
elif [[ $# -ne 0 ]]; then
  usage >&2
  exit 2
fi

if ! command -v cygpath >/dev/null 2>&1 || ! command -v powershell.exe >/dev/null 2>&1; then
  echo "Errore: esegui questo script da Git Bash installato su Windows." >&2
  exit 1
fi

if powershell.exe -NoProfile -Command 'if (Get-Process -Name Kodi -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }'; then
  :
else
  echo "Chiudi Kodi prima di eseguire il reset." >&2
  exit 1
fi

declare -a candidates=()
add_candidate() {
  local path="$1"
  [[ -d "$path/userdata" ]] || return 0
  local existing
  for existing in "${candidates[@]}"; do
    [[ "$existing" == "$path" ]] && return 0
  done
  candidates+=("$path")
}

if [[ -n "$portable_data" ]]; then
  if [[ "$(basename "$portable_data")" != "portable_data" || ! -f "$(dirname "$portable_data")/Kodi.exe" ]]; then
    echo "Errore: il percorso deve essere portable_data accanto a Kodi.exe." >&2
    exit 1
  fi
  add_candidate "$portable_data"
else
  roaming="${APPDATA:-}"
  localapp="${LOCALAPPDATA:-}"
  if [[ -z "$roaming" ]]; then
    roaming="$(powershell.exe -NoProfile -Command '[Environment]::GetFolderPath("ApplicationData")' | tr -d '\r')"
    roaming="$(cygpath -u "$roaming")"
  fi
  if [[ -z "$localapp" ]]; then
    localapp="$(powershell.exe -NoProfile -Command '$env:LOCALAPPDATA' | tr -d '\r')"
    localapp="$(cygpath -u "$localapp")"
  fi
  add_candidate "$roaming/Kodi"
  add_candidate "$localapp/Packages/XBMCFoundation.Kodi_4n2hpmxwrvr6p/LocalCache/Roaming/Kodi"
fi

if [[ ${#candidates[@]} -eq 0 ]]; then
  echo "Non trovo una cartella dati Kodi con userdata. Controlla il percorso o usa --portable-data." >&2
  exit 1
fi

if [[ ${#candidates[@]} -eq 1 ]]; then
  selected="${candidates[0]}"
else
  echo "Ho trovato più profili Kodi:"
  for i in "${!candidates[@]}"; do printf '  %d) %s\n' "$((i + 1))" "${candidates[$i]}"; done
  read -r -p "Numero del profilo da resettare: " choice
  if [[ ! "$choice" =~ ^[0-9]+$ ]] || (( choice < 1 || choice > ${#candidates[@]} )); then
    echo "Scelta non valida." >&2
    exit 1
  fi
  selected="${candidates[$((choice - 1))]}"
fi

parent="$(dirname "$selected")"
leaf="$(basename "$selected")"
stamp="$(date +%Y%m%d-%H%M%S)"
backup="$parent/${leaf}.backup-${stamp}"

echo
echo "Profilo selezionato: $selected"
echo "Backup che verrà creato: $backup"
echo "Kodi si avvierà con dati e impostazioni puliti."
echo
read -r -p 'Per confermare digita esattamente RESET KODI: ' confirmation
if [[ "$confirmation" != "RESET KODI" ]]; then
  echo "Operazione annullata."
  exit 0
fi

mv -- "$selected" "$backup"
echo
echo "Reset completato. Backup conservato in: $backup"
echo "Per ripristinare il profilo, chiudi Kodi e rinomina il backup in '$leaf'."
