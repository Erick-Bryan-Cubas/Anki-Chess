"""
Open Anki Desktop on a test folder of its own: no add-ons, no sync, a profile ready to use.

Your own Anki (collection, add-ons, AnkiWeb login) is never touched: the test Anki keeps
everything in its own base folder (Anki's -b option). The script refuses your Anki's data
folder (or one inside or around it), any folder it didn't create, and to start while an Anki
is open (which would get the test Anki's files instead). Install the add-on there, import cards
and review as a user would; the folder stays between runs until you pass --reset.

    python scripts/anki_teste.py               open the test Anki
    python scripts/anki_teste.py --reset       start again from an empty Anki
    python scripts/anki_teste.py --addon       with the built add-on installed (npm run build:addon)
    python scripts/anki_teste.py --debug       with DevTools on http://localhost:8080
    python scripts/anki_teste.py --info        where the test folder and Anki are

See docs/testes.md ("Anki de teste").
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "dist-anki" / "anki_chess_companion_fork.ankiaddon"
ADDON_FOLDER = "615602402"  # The AnkiWeb id: the folder Anki itself installs it in
PROFILE = "Teste"
# Written in every test folder the script creates: it only uses, and --reset only deletes,
# folders that have it
MARKER = ".ankichess-teste"


# The Microsoft Store's Python writes what it puts in AppData to a private copy that only it
# sees: Anki would open an empty folder there, without the profile or the marker
STORE_PYTHON = sys.platform == "win32" and "WindowsApps" in sys.executable


def default_base() -> Path:
    """
    Outside the repository (and OneDrive): Anki's collection doesn't like synced folders. On
    Windows, in the user's folder and not in AppData (see STORE_PYTHON).
    """
    if sys.platform == "win32":
        return Path.home() / "AnkiChess-teste"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "AnkiChess-teste"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "ankichess-teste"


def personal_bases() -> list[Path]:
    """Where Anki keeps your own data: the test Anki never uses these, nor anything inside them."""
    bases = []
    if sys.platform == "win32":
        bases.append(Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "Anki2")
    elif sys.platform == "darwin":
        bases.append(Path.home() / "Library" / "Application Support" / "Anki2")
    else:
        bases.append(Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Anki2")
        bases.append(Path.home() / ".anki2")
    if os.environ.get("ANKI_BASE"):
        bases.append(Path(os.environ["ANKI_BASE"]))
    return [b.expanduser().resolve() for b in bases]


def check_base(base: Path) -> None:
    """Refuses a folder that could hold anything but this script's test Anki."""
    for personal in personal_bases():
        if base == personal or personal in base.parents or base in personal.parents:
            raise SystemExit(f"Recusado: {base} é ou contém a pasta do seu Anki pessoal ({personal}).")
    if base == Path.home().resolve() or base.parent == base:
        raise SystemExit(f"Recusado: {base} não pode ser a pasta do Anki de teste.")
    appdata = [Path(os.environ[v]).resolve() for v in ("APPDATA", "LOCALAPPDATA") if os.environ.get(v)]
    if STORE_PYTHON and any(base == a or a in base.parents for a in appdata):
        raise SystemExit(
            f"Recusado: {base} fica no AppData, que o Python da Microsoft Store grava numa cópia que o "
            "Anki não vê. Escolha outra pasta com --base (o padrão já fica fora)."
        )
    if base.exists() and any(base.iterdir()) and not (base / MARKER).is_file():
        raise SystemExit(
            f"Recusado: {base} já tem arquivos e não foi criada por este script. Escolha outra pasta com --base."
        )


def find_anki(explicit: str | None) -> Path:
    candidates = []
    if explicit or os.environ.get("ANKI_EXE"):
        candidates.append(Path(explicit or os.environ["ANKI_EXE"]))
    if sys.platform == "win32":
        for root in (os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            if root:
                candidates += [Path(root) / "Anki" / "anki.exe", Path(root) / "Programs" / "Anki" / "anki.exe"]
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Anki.app/Contents/MacOS/anki"))
    found = shutil.which("anki")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise SystemExit("Anki Desktop não encontrado. Informe o executável com --anki CAMINHO ou ANKI_EXE.")


def anki_running() -> bool | None:
    """
    Whether an Anki is open (None: unknown). A second Anki hands its arguments to the one
    already open, which would open your profile with them.
    """
    try:
        if sys.platform == "win32":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq anki.exe", "/NH"], capture_output=True, text=True)
            return "anki.exe" in out.stdout.lower() if out.returncode == 0 else None
        # The process's own name, not its command line (which would match this script)
        out = subprocess.run(["pgrep", "-ix", "anki"], capture_output=True, text=True)
        return {0: True, 1: False}.get(out.returncode)
    except OSError:
        return None


def prepare_profile(anki: Path, base: Path, language: str) -> bool:
    """
    The profile, created ahead so Anki opens on it: no first-run questions, sync and update
    checks off. Uses Anki's own code (its app_packages); without it, Anki asks on first run.
    """
    if (base / "prefs21.db").is_file():
        return True
    packages = anki.parent / "app_packages"
    if packages.is_dir():
        sys.path.insert(0, str(packages))
    try:
        from aqt.profiles import ProfileManager
    except Exception as error:  # Another Python than Anki's, or another layout
        print(f"(Perfil não criado antes: {error}. O Anki vai perguntar idioma e perfil.)")
        return False
    profiles = ProfileManager(base)
    profiles.setupMeta()
    profiles.create(PROFILE)
    profiles.load(PROFILE)
    profiles.meta.update(firstRun=False, defaultLang=language, updates=False)
    profiles.profile["autoSync"] = False
    profiles.save()
    profiles.db.close()
    return True


def install_addon(base: Path) -> None:
    if not PACKAGE.is_file():
        raise SystemExit(f"Falta {PACKAGE.relative_to(ROOT)}: rode npm run build:addon antes.")
    target = base / "addons21" / ADDON_FOLDER
    shutil.rmtree(target, ignore_errors=True)
    with ZipFile(PACKAGE) as package:
        package.extractall(target)
    print(f"Add-on instalado de {PACKAGE.relative_to(ROOT)}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=Path(os.environ.get("ANKI_TESTE_BASE", default_base())),
                        help="pasta do Anki de teste (padrão: %(default)s)")
    parser.add_argument("--anki", help="executável do Anki Desktop (ou a variável ANKI_EXE)")
    parser.add_argument("--reset", action="store_true", help="apaga o Anki de teste e começa do zero")
    parser.add_argument("--addon", action="store_true", help="instala o add-on de dist-anki/ (npm run build:addon)")
    parser.add_argument("--lang", default="pt_BR", help="idioma do Anki num perfil novo (padrão: pt_BR)")
    parser.add_argument("--debug", action="store_true", help="DevTools dos cartões em http://localhost:8080")
    parser.add_argument("--info", action="store_true", help="mostra as pastas e sai")
    parser.add_argument("--sem-checar-anki", action="store_true",
                        help="abre mesmo sem conseguir conferir se há um Anki aberto")
    parser.add_argument("arquivo", nargs="?", type=Path, help="um .apkg, .colpkg ou .ankiaddon para o Anki abrir")
    args = parser.parse_args()

    anki = find_anki(args.anki)
    base = args.base.expanduser().resolve()
    print(f"Anki: {anki}\nPasta de teste: {base}")
    if args.info:
        return 0

    check_base(base)
    running = anki_running()
    if running is not False:
        print(
            "Feche o Anki aberto antes: um segundo Anki repassa tudo para o primeiro, que abriria o seu perfil."
            if running
            else "Não deu para conferir se há um Anki aberto: feche-o e use --sem-checar-anki para abrir assim mesmo."
        )
        if running or not args.sem_checar_anki:
            return 1
    if args.reset and (base / MARKER).is_file():
        shutil.rmtree(base)
        print("Anki de teste apagado.")
    base.mkdir(parents=True, exist_ok=True)
    (base / MARKER).write_text("Pasta do Anki de teste do AnkiChess (scripts/anki_teste.py).\n", encoding="utf-8")

    prepared = prepare_profile(anki, base, args.lang)
    if args.addon:
        install_addon(base)

    env = dict(os.environ)
    env.pop("ANKI_BASE", None)  # The test folder comes only from -b
    if args.debug:
        env["QTWEBENGINE_REMOTE_DEBUGGING"] = "8080"
        print("DevTools: abra http://localhost:8080 no Chrome com um cartão na tela.")
    command = [str(anki), "-b", str(base)]
    if prepared:
        command += ["-p", PROFILE]
    if args.arquivo:
        command.append(str(args.arquivo.resolve()))
    print("Abrindo o Anki de teste. Feche-o para voltar ao terminal.")
    return subprocess.run(command, env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
