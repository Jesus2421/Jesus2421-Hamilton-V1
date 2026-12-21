from __future__ import annotations

import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


PROJECTS_ROOT = Path(r"C:\Users\popietario\Documents\DesarrolloDeSoftware")


class ProjectCreationError(Exception):
    """Raised when a local or GitHub project cannot be created."""


@dataclass(frozen=True)
class CreatedProject:
    path: Path
    github_url: str | None


def default_projects_directory() -> Path:
    return PROJECTS_ROOT


def _validate_project_name(name: str) -> None:
    if (
        not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name)
        or name in {".", ".."}
        or name.endswith(".")
    ):
        raise ProjectCreationError(
            "El nombre solo puede contener letras, números, puntos, guiones y guiones bajos."
        )


def _git_bash_installation() -> tuple[Path, Path, Path]:
    git_path = shutil.which("git")
    install_roots = []
    if git_path:
        install_roots.append(Path(git_path).resolve().parent.parent)
    install_roots.extend(
        Path(base) / "Git"
        for base in (
            Path(r"C:\Program Files"),
            Path(r"C:\Program Files (x86)"),
            Path.home() / "AppData" / "Local" / "Programs",
        )
    )

    for root in install_roots:
        git_bash = root / "git-bash.exe"
        mintty = root / "usr" / "bin" / "mintty.exe"
        bash = root / "usr" / "bin" / "bash.exe"
        if git_bash.is_file() and mintty.is_file() and bash.is_file():
            return root, mintty, bash
    raise ProjectCreationError(
        "No se encontró Git Bash. Comprueba la instalación de Git for Windows."
    )


def launch_git_bash_project_creation(name: str) -> subprocess.Popen[bytes]:
    _validate_project_name(name)
    try:
        root = default_projects_directory().resolve()
    except OSError as exc:
        raise ProjectCreationError(f"No se puede acceder a la carpeta destino: {exc}") from exc
    project_path = root / name
    if project_path.exists():
        raise ProjectCreationError(f"Ya existe una carpeta con ese nombre: {project_path}")

    install_root, mintty, bash = _git_bash_installation()
    quoted_root = shlex.quote(str(root))
    quoted_name = shlex.quote(name)
    readme = " ".join(
        shlex.quote(line)
        for line in (f"# {name}", "", "Proyecto creado con Hamilton.")
    )
    ignore_entries = " ".join(shlex.quote(line) for line in (".env", ".DS_Store", "Thumbs.db"))
    script = f"""root="$(cygpath -u -- {quoted_root})"
status=$?
if [ "$status" -ne 0 ] || [ -z "$root" ]; then
    printf 'No se pudo resolver la carpeta de proyectos.\\n'
    status=1
else
    name={quoted_name}
    project="$root/$name"
    status=0
    if [ -e "$project" ]; then
        printf 'Ya existe una carpeta con ese nombre: %s\\n' "$project"
        status=1
    else
        mkdir -p "$project" &&
        cd "$project" &&
        printf '%s\\n' {readme} > README.md &&
        printf '%s\\n' {ignore_entries} > .gitignore &&
        git init -b main &&
        git add README.md .gitignore &&
        git commit -m 'Initial commit'
        status=$?
        if [ "$status" -eq 0 ]; then
            if ! command -v gh >/dev/null 2>&1; then
                printf 'GitHub CLI (gh) no está disponible en Git Bash.\\n'
                status=127
            else
                gh auth status --hostname github.com
                status=$?
                if [ "$status" -eq 0 ]; then
                    gh repo create "$name" --private --source . --remote origin --push
                    status=$?
                fi
            fi
        fi
    fi
fi
if [ "$status" -eq 0 ]; then
    printf '\\nProyecto creado y enviado a GitHub: %s\\n' "$project"
else
    printf '\\nLa creación terminó con error (código %s).\\n' "$status"
fi
read -r -p 'Pulsa Enter para cerrar esta ventana...'
exit "$status"
"""
    try:
        return subprocess.Popen(
            [
                str(mintty),
                "--title",
                "Hamilton - Crear proyecto",
                "--exec",
                str(bash),
                "--login",
                "-c",
                script,
            ],
            cwd=str(install_root),
        )
    except OSError as exc:
        raise ProjectCreationError(f"No se pudo abrir Git Bash: {exc}") from exc


def _run_command(arguments: list[str], cwd: Path | None = None) -> str:
    try:
        result = subprocess.run(
            arguments,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise ProjectCreationError(f"No se encontró el ejecutable {arguments[0]!r}.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        raise ProjectCreationError(detail) from exc
    except OSError as exc:
        raise ProjectCreationError(f"No se pudo ejecutar {arguments[0]!r}: {exc}") from exc
    return result.stdout.strip()


def create_git_project(name: str) -> CreatedProject:
    _validate_project_name(name)

    for executable in ("git", "gh"):
        if shutil.which(executable) is None:
            install_hint = (
                " Instala GitHub CLI desde https://cli.github.com/."
                if executable == "gh"
                else ""
            )
            raise ProjectCreationError(f"No se encontró {executable} en PATH.{install_hint}")

    _run_command(["gh", "auth", "status", "--hostname", "github.com"])

    try:
        parent = default_projects_directory().resolve()
        project_path = parent / name
        if project_path.exists():
            raise ProjectCreationError(f"Ya existe una carpeta con ese nombre: {project_path}")
    except OSError as exc:
        raise ProjectCreationError(f"No se puede acceder a la carpeta destino: {exc}") from exc

    try:
        project_path.mkdir(parents=True)
        (project_path / "README.md").write_text(
            f"# {name}\n\nProyecto creado con Hamilton.\n",
            encoding="utf-8",
        )
        (project_path / ".gitignore").write_text(
            ".env\n.DS_Store\nThumbs.db\n",
            encoding="utf-8",
        )

        _run_command(["git", "init", "-b", "main"], cwd=project_path)
        _run_command(["git", "add", "README.md", ".gitignore"], cwd=project_path)
        _run_command(
            ["git", "commit", "-m", "Initial commit"],
            cwd=project_path,
        )
    except (OSError, ProjectCreationError) as exc:
        raise ProjectCreationError(
            f"No se pudo preparar el repositorio local en {project_path}: {exc}"
        ) from exc

    try:
        output = _run_command(
            [
                "gh",
                "repo",
                "create",
                name,
                "--private",
                "--source",
                str(project_path),
                "--remote",
                "origin",
                "--push",
            ],
            cwd=project_path,
        )
    except ProjectCreationError as exc:
        raise ProjectCreationError(
            f"El repositorio local quedó creado en {project_path}, "
            f"pero no se pudo terminar la creación en GitHub: {exc}. "
            "Comprueba GitHub antes de volver a intentarlo."
        ) from exc

    github_url = next(
        (line.strip() for line in output.splitlines() if line.strip().startswith("https://")),
        None,
    )
    return CreatedProject(project_path, github_url)


def main() -> int:
    print("Crear un repositorio privado de GitHub")
    print(f"Los proyectos se guardarán dentro de {default_projects_directory()}.")
    name = input("Nombre del proyecto: ").strip()
    if not name:
        print("No se indicó un nombre; no se creó ningún proyecto.")
        return 1

    destination = default_projects_directory() / name
    confirmation = input(
        f"Se creará {destination} y un repositorio privado en GitHub. ¿Continuar? [s/N] "
    ).strip().lower()
    if confirmation not in {"s", "si", "sí", "y", "yes"}:
        print("Operación cancelada.")
        return 0

    try:
        project = create_git_project(name)
    except ProjectCreationError as exc:
        print(f"No se pudo crear el proyecto: {exc}")
        return 1

    print(f"Proyecto creado: {project.path}")
    if project.github_url:
        print(f"GitHub: {project.github_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
