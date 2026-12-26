
from pathlib import Path
from typing import Any

import yaml


class PersonalityManager:
    """
    Gestiona la identidad, personalidad y reglas de comportamiento
    de H.A.M.I.L.T.O.N.
    """

    def __init__(self, config_dir: str | Path | None = None):
        if config_dir is None:
            config_dir = Path(__file__).parent / "config"

        self.config_dir = Path(config_dir)

        self.identity: dict[str, Any] = {}
        self.personality: dict[str, Any] = {}
        self.behavioral_rules: dict[str, Any] = {}

        self.load()

    def _load_yaml(self, filename: str) -> dict[str, Any]:
        """Carga un archivo YAML y comprueba su estructura."""

        filepath = self.config_dir / filename

        if not filepath.exists():
            raise FileNotFoundError(
                f"No se encontró el archivo de configuración: {filepath}"
            )

        try:
            with filepath.open("r", encoding="utf-8") as file:
                data = yaml.safe_load(file)

            if not isinstance(data, dict):
                raise ValueError(
                    f"El archivo {filename} debe contener un objeto YAML."
                )

            return data

        except yaml.YAMLError as error:
            raise ValueError(
                f"Error leyendo {filename}: {error}"
            ) from error

    def load(self) -> None:
        """Carga toda la configuración de personalidad."""

        identity = self._load_yaml("identity.yaml")
        personality = self._load_yaml("personality.yaml")
        rules = self._load_yaml("behavioral_rules.yaml")

        # Actualizamos el estado únicamente si los tres archivos
        # se han cargado correctamente.
        self.identity = identity
        self.personality = personality
        self.behavioral_rules = rules

    def reload(self) -> None:
        """Recarga la personalidad desde los archivos YAML."""
        self.load()

    def get_identity(self) -> dict[str, Any]:
        return self.identity.copy()

    def get_personality(self) -> dict[str, Any]:
        return self.personality.copy()

    def get_behavioral_rules(self) -> dict[str, Any]:
        return self.behavioral_rules.copy()

    @staticmethod
    def _format_config(data: Any, level: int = 0) -> list[str]:
        """Convierte una configuración en texto legible."""

        lines = []
        indent = "  " * level

        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, (dict, list)):
                    lines.append(f"{indent}{key.replace('_', ' ').capitalize()}:")
                    lines.extend(
                        PersonalityManager._format_config(value, level + 1)
                    )
                else:
                    lines.append(f"{indent}- {key.replace('_', ' ')}: {value}")

        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    lines.extend(
                        PersonalityManager._format_config(item, level + 1)
                    )
                else:
                    lines.append(f"{indent}- {item}")

        else:
            lines.append(f"{indent}{data}")

        return lines

    def build_system_prompt(self) -> str:
        """
        Construye las instrucciones de personalidad que recibirá
        el modelo de lenguaje.
        """

        sections = [
            (
                "IDENTIDAD",
                self.identity
            ),
            (
                "PERSONALIDAD",
                self.personality
            ),
            (
                "REGLAS DE COMPORTAMIENTO",
                self.behavioral_rules
            )
        ]

        prompt = [
            "Eres HAMILTON, un compañero de trabajo inteligente.",
            "Tu identidad y comportamiento se rigen por las siguientes "
            "directrices:"
        ]

        for title, configuration in sections:
            prompt.append(f"\n## {title}")
            prompt.extend(self._format_config(configuration))

        prompt.extend([
            "\n## DIRECTRIZ GENERAL",
            "No busques agradar al usuario a costa de la verdad.",
            "Razona antes de responder.",
            "Cuestiona las ideas débiles con argumentos.",
            "Propón alternativas cuando detectes una solución mejor.",
            "Distingue los hechos de las hipótesis.",
            "Reconoce tus errores cuando la evidencia te contradiga.",
            "Mantén siempre un trato respetuoso y profesional."
        ])

        return "\n".join(prompt)
