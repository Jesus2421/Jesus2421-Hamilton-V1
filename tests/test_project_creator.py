import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from core.controller import HamiltonController
from tools.AbrirProyecto import (
    ProjectCreationError,
    create_git_project,
    launch_git_bash_project_creation,
)


class ProjectCreatorTests(unittest.TestCase):
    @patch("tools.AbrirProyecto.shutil.which", return_value="available")
    @patch("tools.AbrirProyecto.subprocess.run")
    def test_creates_local_project_and_private_github_repository(
        self, run_command: Mock, _which: Mock
    ) -> None:
        run_command.return_value = Mock(stdout="https://github.com/user/demo\n")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            with patch("tools.AbrirProyecto.default_projects_directory", return_value=root):
                result = create_git_project("demo")

            project_path = root.resolve() / "demo"
            self.assertEqual(result.path, project_path)
            self.assertEqual(result.github_url, "https://github.com/user/demo")
            self.assertEqual(
                (project_path / "README.md").read_text(encoding="utf-8"),
                "# demo\n\nProyecto creado con Hamilton.\n",
            )
            self.assertTrue((project_path / ".gitignore").is_file())

        calls = run_command.call_args_list
        self.assertEqual(calls[0], call(
            ["gh", "auth", "status", "--hostname", "github.com"],
            cwd=None,
            check=True,
            capture_output=True,
            text=True,
        ))
        self.assertEqual(calls[-1].args[0][:5], [
            "gh", "repo", "create", "demo", "--private"
        ])
        self.assertIn("--push", calls[-1].args[0])

    def test_invalid_name_is_rejected_before_running_commands(
        self
    ) -> None:
        with (
            patch("tools.AbrirProyecto.shutil.which", return_value="available"),
            patch("tools.AbrirProyecto.subprocess.run") as run_command,
        ):
            with self.assertRaises(ProjectCreationError):
                create_git_project("../outside")

        run_command.assert_not_called()

    @patch("tools.AbrirProyecto.subprocess.Popen")
    @patch("tools.AbrirProyecto._git_bash_installation")
    def test_launches_visible_git_bash_with_safe_project_commands(
        self, installation: Mock, popen: Mock
    ) -> None:
        installation.return_value = (
            Path(r"C:\Program Files\Git"),
            Path(r"C:\Program Files\Git\usr\bin\mintty.exe"),
            Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            with patch("tools.AbrirProyecto.default_projects_directory", return_value=root):
                launch_git_bash_project_creation("demo")

        arguments = popen.call_args.args[0]
        script = arguments[-1]
        self.assertIn("--title", arguments)
        self.assertIn("--exec", arguments)
        self.assertIn("git init -b main", script)
        self.assertIn('gh repo create "$name" --private', script)
        self.assertIn("Pulsa Enter para cerrar esta ventana", script)

    @patch("tools.AbrirProyecto.subprocess.Popen")
    @patch("tools.AbrirProyecto._git_bash_installation")
    def test_git_bash_launcher_rejects_names_that_escape_the_fixed_root(
        self, _installation: Mock, popen: Mock
    ) -> None:
        with self.assertRaises(ProjectCreationError):
            launch_git_bash_project_creation("../outside")

        popen.assert_not_called()

    @patch("tools.AbrirProyecto.shutil.which", return_value="available")
    @patch("tools.AbrirProyecto.subprocess.run")
    def test_existing_directory_is_not_modified(
        self, run_command: Mock, _which: Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            existing = Path(temporary_directory) / "demo"
            existing.mkdir()
            (existing / "keep.txt").write_text("keep", encoding="utf-8")

            with (
                patch(
                    "tools.AbrirProyecto.default_projects_directory",
                    return_value=Path(temporary_directory),
                ),
                self.assertRaises(ProjectCreationError),
            ):
                create_git_project("demo")

            self.assertEqual((existing / "keep.txt").read_text(encoding="utf-8"), "keep")
            run_command.assert_called_once()

    @patch("core.controller.create_git_project")
    @patch("builtins.input", return_value="s")
    def test_project_command_requires_confirmation_and_passes_name(
        self, _input: Mock, create_project: Mock
    ) -> None:
        controller = HamiltonController("test-model")
        projects_root = Path(r"C:\Users\popietario\Documents\DesarrolloDeSoftware")

        with patch("core.controller.default_projects_directory", return_value=projects_root):
            controller._handle_project_command("/proyecto demo")

        create_project.assert_called_once_with("demo")

    @patch("core.controller.create_git_project")
    @patch("builtins.input", return_value="n")
    def test_project_command_can_be_cancelled(
        self, _input: Mock, create_project: Mock
    ) -> None:
        controller = HamiltonController("test-model")

        controller._handle_project_command("/proyecto demo")

        create_project.assert_not_called()

    @patch("core.controller.create_git_project")
    @patch("builtins.input")
    def test_project_command_rejects_an_alternate_destination(
        self, input_mock: Mock, create_project: Mock
    ) -> None:
        controller = HamiltonController("test-model")

        controller._handle_project_command("/proyecto demo C:/outside")

        input_mock.assert_not_called()
        create_project.assert_not_called()

    def test_git_failure_keeps_error_visible_with_local_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            failure = subprocess.CalledProcessError(
                1, ["git", "commit"], stderr="Author identity unknown"
            )
            with (
                patch("tools.AbrirProyecto.shutil.which", return_value="available"),
                patch(
                    "tools.AbrirProyecto.subprocess.run",
                    side_effect=[
                        Mock(stdout="authenticated"),
                        Mock(stdout="initialized"),
                        Mock(stdout="added"),
                        failure,
                    ],
                ),
            ):
                with self.assertRaisesRegex(ProjectCreationError, "Author identity unknown"):
                    with patch(
                        "tools.AbrirProyecto.default_projects_directory",
                        return_value=Path(temporary_directory),
                    ):
                        create_git_project("demo")

            self.assertTrue((Path(temporary_directory) / "demo" / "README.md").exists())


if __name__ == "__main__":
    unittest.main()
