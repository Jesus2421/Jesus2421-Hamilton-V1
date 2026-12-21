import sys
import types
import unittest
from unittest.mock import Mock, patch

import main


class MainEntryPointTests(unittest.TestCase):
    def test_starts_gui_by_default(self) -> None:
        gui_main = Mock()
        gui_module = types.ModuleType("interface.gui")
        gui_module.__dict__["main"] = gui_main

        with patch.dict(sys.modules, {"interface.gui": gui_module}):
            main.main([])

        gui_main.assert_called_once_with()

    def test_cli_flag_preserves_console_startup(self) -> None:
        with (
            patch("main.print_header") as print_header,
            patch("main.check_python") as check_python,
            patch("main.check_torch_cuda") as check_torch_cuda,
            patch("main.check_ollama", return_value=[]),
        ):
            main.main(["--cli"])

        print_header.assert_called_once_with()
        check_python.assert_called_once_with()
        check_torch_cuda.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
