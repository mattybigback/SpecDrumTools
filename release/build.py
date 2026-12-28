"""
Builds the release archive for the computer it runs on: the specdrum-tools
program, the libraries it needs and their licences.

    pip install -r requirements.txt pyinstaller
    python release/build.py
"""
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import urllib.request
from importlib import metadata
from pathlib import Path

import soundfile

PROJECT_DIR = Path(__file__).resolve().parent.parent
RELEASE_DIR = PROJECT_DIR / "release"
BUILD_DIR = PROJECT_DIR / "build"
# Apart from PyInstaller's working folder, which has the program's name
PROGRAM_BUILD_DIR = BUILD_DIR / "program"
DIST_DIR = PROJECT_DIR / "dist"
PROGRAM_NAME = "specdrum-tools"

# Not used by the tools. readline is also GPL, which would cover the whole program
EXCLUDED_MODULES = ("readline", "tkinter", "sqlite3", "matplotlib", "setuptools", "pip")

# The libsndfile that the codec licences in release/licenses were checked for
LIBSNDFILE_VERSION = "1.2.2"
# The licences of the libraries built into Python, from the source of its version
PYTHON_NOTICES_URL = "https://raw.githubusercontent.com/python/cpython/v{version}/Doc/license.rst"

LICENSE_FILE_NAME = re.compile(r"licen[cs]e|copying|notice", re.IGNORECASE)

PLATFORM_NAMES = {"win32": "windows", "linux": "linux"}
MACHINE_NAMES = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}


def check_libsndfile_version():
    found = soundfile.__libsndfile_version__
    if found != LIBSNDFILE_VERSION:
        sys.exit(f"Error: soundfile now has libsndfile {found}, not {LIBSNDFILE_VERSION}. Check which "
                 "codecs it includes, update their licences in release/licenses and "
                 "THIRD-PARTY-NOTICES.txt, then update LIBSNDFILE_VERSION in release/build.py")


def download_python_notices():
    url = PYTHON_NOTICES_URL.format(version=platform.python_version())
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read()
    except OSError as error:
        sys.exit(f"Error: could not download {url}: {error}")


def run_pyinstaller(tool_modules):
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
               "--name", PROGRAM_NAME, "--paths", str(PROJECT_DIR),
               "--workpath", str(BUILD_DIR), "--distpath", str(PROGRAM_BUILD_DIR),
               "--specpath", str(BUILD_DIR)]
    # specdrum_tools.py runs the tools by name, so PyInstaller can't see them
    for module in tool_modules:
        command += ["--hidden-import", module]
    for module in EXCLUDED_MODULES:
        command += ["--exclude-module", module]
    subprocess.run([*command, str(PROJECT_DIR / "specdrum_tools.py")], check=True)


def required_packages():
    lines = (PROJECT_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
    names = [re.split(r"[=<>~!;\[ ]", line.strip())[0] for line in lines
             if line.strip() and not line.startswith("#")]
    return [*names, "pyinstaller"]  # its bootloader is part of the program


def copy_package_licenses(licenses_dir):
    for name in required_packages():
        package = metadata.distribution(name)
        license_files = [file for file in package.files
                         if file.parts[0].endswith(".dist-info")
                         and any(LICENSE_FILE_NAME.search(part) for part in file.parts[1:])]
        if not license_files:
            sys.exit(f"Error: no licence file found for {name}")
        package_dir = licenses_dir / f"{name}-{package.version}"
        package_dir.mkdir()
        for file in license_files:
            # Keeping the folders: a package may have several files of one name
            target = package_dir.joinpath(*file.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file.locate(), target)


def copy_python_license(licenses_dir):
    candidates = (Path(sys.base_prefix) / "LICENSE.txt",
                  Path(sysconfig.get_path("stdlib")) / "LICENSE.txt")
    for path in candidates:
        if path.is_file():
            shutil.copy(path, licenses_dir / "CPython.txt")
            return
    sys.exit("Error: Python's licence file was not found")


def copy_linux_library_licenses(program, licenses_dir):
    """Licences of the system libraries PyInstaller copied from a Debian or Ubuntu system."""
    from PyInstaller.archive.readers import CArchiveReader

    # The libraries packed into the program, leaving out those inside Python packages
    libraries = [name for name in CArchiveReader(str(program)).toc
                 if ".so" in name and "/" not in name]
    for library in sorted(libraries):
        search = subprocess.run(["dpkg", "-S", f"*/{library}"],
                                capture_output=True, text=True, check=False)
        if search.returncode != 0:
            print(f"Note: {library} is not from a system package")
            continue
        package = search.stdout.split(":")[0]
        notice = Path("/usr/share/doc") / package / "copyright"
        if not notice.is_file():
            sys.exit(f"Error: no licence file found for {package} ({library})")
        shutil.copy(notice, licenses_dir / f"system-{package}.txt")


def main():
    sys.path.insert(0, str(PROJECT_DIR))
    from specdrum_tools import COMMANDS

    # Before the slow part, as either of these can stop the build
    check_libsndfile_version()
    python_notices = download_python_notices()

    run_pyinstaller([module for module, _ in COMMANDS.values()])

    # The folder that gets archived: the program and the files that go with it
    program_dir = DIST_DIR / PROGRAM_NAME
    shutil.rmtree(program_dir, ignore_errors=True)
    program_dir.mkdir(parents=True)
    program_name = PROGRAM_NAME + (".exe" if sys.platform == "win32" else "")
    program = Path(shutil.copy(PROGRAM_BUILD_DIR / program_name, program_dir))
    licenses_dir = program_dir / "licenses"
    # Texts that aren't in any installed package: the C libraries inside them
    shutil.copytree(RELEASE_DIR / "licenses", licenses_dir)
    copy_package_licenses(licenses_dir)
    copy_python_license(licenses_dir)
    (licenses_dir / "CPython-incorporated-software.rst").write_bytes(python_notices)
    # libsndfile's licence, which is otherwise only inside the program
    libsndfile_license = metadata.distribution("soundfile").locate_file("_soundfile_data/COPYING")
    shutil.copy(libsndfile_license, licenses_dir / "libsndfile.txt")
    if sys.platform == "linux":
        copy_linux_library_licenses(program, licenses_dir)
    shutil.copy(RELEASE_DIR / "THIRD-PARTY-NOTICES.txt", program_dir)
    for name in ("LICENSE", "README.md"):
        shutil.copy(PROJECT_DIR / name, program_dir)

    system = PLATFORM_NAMES[sys.platform]
    machine = MACHINE_NAMES[platform.machine().lower()]
    # tar.gz keeps the program executable on Linux
    archive = shutil.make_archive(str(DIST_DIR / f"{PROGRAM_NAME}-{system}-{machine}"),
                                  "zip" if sys.platform == "win32" else "gztar",
                                  root_dir=DIST_DIR, base_dir=PROGRAM_NAME)
    print(f"Release archive written to {archive}")


if __name__ == "__main__":
    main()
