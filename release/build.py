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
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

PROJECT_DIR = Path(__file__).resolve().parent.parent
RELEASE_DIR = PROJECT_DIR / "release"
BUILD_DIR = PROJECT_DIR / "build"
# Apart from PyInstaller's working folder, which has the program's name
PROGRAM_BUILD_DIR = BUILD_DIR / "program"
DIST_DIR = PROJECT_DIR / "dist"
PROGRAM_NAME = "specdrum-tools"

# Not used by the tools. readline is also GPL, which would cover the whole program
EXCLUDED_MODULES = ("readline", "tkinter", "sqlite3", "matplotlib", "setuptools", "pip")

LICENSE_FILE_NAME = re.compile(r"licen[cs]e|copying|notice", re.IGNORECASE)

PLATFORM_NAMES = {"win32": "windows", "linux": "linux"}
MACHINE_NAMES = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}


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
    # Debugging symbols more than double the size of some Python libraries
    if sys.platform == "linux":
        command.append("--strip")
    subprocess.run([*command, str(PROJECT_DIR / "specdrum_tools.py")], check=True)


def required_packages():
    """The packages in requirements.txt and everything they depend on."""
    lines = (PROJECT_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
    waiting = [Requirement(line) for line in lines if line.strip() and not line.startswith("#")]
    names = set()
    while waiting:
        requirement = waiting.pop()
        # Leaves out optional extras, and packages for other systems
        if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
            continue
        name = re.sub(r"[-_.]+", "-", requirement.name).lower()
        if name not in names:
            names.add(name)
            waiting += [Requirement(line) for line in metadata.requires(name) or []]
    return [*sorted(names), "pyinstaller"]  # its bootloader is part of the program


def is_license_file(file):
    """Whether a file of an installed package is a licence or notice."""
    if file.suffix in (".py", ".pyc", ".pyi"):
        return False
    # Anything in a licences folder of the package's metadata, or named as a licence
    in_metadata = file.parts[0].endswith(".dist-info")
    parts = file.parts[1:] if in_metadata else file.parts[-1:]
    return any(LICENSE_FILE_NAME.search(part) for part in parts)


def copy_package_licenses(licenses_dir):
    for name in required_packages():
        package = metadata.distribution(name)
        license_files = [file for file in package.files or [] if is_license_file(file)]
        if not license_files:
            print(f"Note: {name} has no licence file")
        for file in license_files:
            # Keeping the folders: a package may have several files of one name
            in_metadata = file.parts[0].endswith(".dist-info")
            parts = file.parts[1:] if in_metadata else file.parts
            target = licenses_dir.joinpath(f"{name}-{package.version}", *parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file.locate(), target)


def copy_python_license(licenses_dir):
    candidates = (Path(sys.base_prefix) / "LICENSE.txt",
                  Path(sysconfig.get_path("stdlib")) / "LICENSE.txt")
    for path in candidates:
        if path.is_file():
            shutil.copy(path, licenses_dir / "CPython.txt")
            return
    print("Note: Python's licence file was not found")


def copy_linux_library_licenses(program, licenses_dir):
    """Licences of the system libraries PyInstaller copied from a Debian or Ubuntu system."""
    from PyInstaller.archive.readers import CArchiveReader

    # The libraries packed into the program, leaving out those inside Python packages
    libraries = [name for name in CArchiveReader(str(program)).toc
                 if ".so" in name and "/" not in name]
    # Only where the system keeps its libraries: other programs have their own copies
    folders = [Path(root) / sysconfig.get_config_var("MULTIARCH") for root in ("/usr/lib", "/lib")]
    for library in sorted(libraries):
        for folder in folders:
            search = subprocess.run(["dpkg", "-S", str(folder / library)],
                                    capture_output=True, text=True, check=False)
            if search.returncode == 0:
                break
        else:
            print(f"Note: {library} is not from a system package")
            continue
        package = search.stdout.split(":")[0]
        notice = Path("/usr/share/doc") / package / "copyright"
        if notice.is_file():
            shutil.copy(notice, licenses_dir / f"system-{package}.txt")
        else:
            print(f"Note: {package} has no licence file")


def main():
    sys.path.insert(0, str(PROJECT_DIR))
    from specdrum_tools import COMMANDS

    run_pyinstaller([module for module, _ in COMMANDS.values()])

    # The folder that gets archived: the program and the files that go with it
    program_dir = DIST_DIR / PROGRAM_NAME
    shutil.rmtree(program_dir, ignore_errors=True)
    program_dir.mkdir(parents=True)
    program_name = PROGRAM_NAME + (".exe" if sys.platform == "win32" else "")
    program = Path(shutil.copy(PROGRAM_BUILD_DIR / program_name, program_dir))
    licenses_dir = program_dir / "licenses"
    licenses_dir.mkdir()
    copy_package_licenses(licenses_dir)
    copy_python_license(licenses_dir)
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
