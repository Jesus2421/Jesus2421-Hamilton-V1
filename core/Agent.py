from __future__ import annotations

from collections.abc import Callable, Mapping
from io import BytesIO
from typing import Any
from urllib.error import HTTPError

from tools.web_search import SearchResult, search_web


MAX_TOOL_CALLS = 3


class AgentError(RuntimeError):
    """Raised when Ollama returns an invalid tool call or response."""


def _search(arguments: dict[str, Any]) -> str:
    query = arguments.get("query")
    if not isinstance(query, str):
        raise AgentError("La herramienta de búsqueda requiere una consulta de texto.")

    results = search_web(query)
    if not results:
        return "No se encontraron resultados para esta búsqueda."
    return _format_search_results(results)


def _format_search_results(results: list[SearchResult]) -> str:
    return "\n\n".join(
        f"[{index}] {result.title}\nURL: {result.url}\nExtracto: {result.snippet}"
        for index, result in enumerate(results, start=1)
    )


HERRAMIENTAS: dict[str, dict[str, Any]] = {
    "buscar_en_internet": {
        "descripcion": (
            "Busca información actual en Internet cuando la pregunta requiera "
            "datos recientes o el usuario pida explícitamente buscar. Usa solo "
            "el tema público necesario; no incluyas datos personales, secretos "
            "ni detalles privados de la conversación en la consulta."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Consulta breve y específica para el buscador.",
                }
            },
            "required": ["query"],
        },
        "funcion": _search,
    }
}


class HamiltonAgent:
    def __init__(
        self,
        motor_ia: Callable[
            [list[dict[str, Any]], list[dict[str, Any]] | None], dict[str, Any]
        ],
        herramientas: Mapping[str, dict[str, Any]] = HERRAMIENTAS,
    ) -> None:
        self.motor_ia = motor_ia
        self.herramientas = herramientas
        self.ultima_respuesta: dict[str, Any] = {}
        self.modelos_sin_herramientas: set[str] = set()

    def procesar(
        self,
        mensajes: list[dict[str, Any]],
        modelo: str | None = None,
    ) -> str:
        historial = list(mensajes)
        definiciones: list[dict[str, Any]] = [
            {
                "type": "function",
                "function": {
                    "name": nombre,
                    "description": herramienta["descripcion"],
                    "parameters": herramienta["parametros"],
                },
            }
            for nombre, herramienta in self.herramientas.items()
        ]
        herramientas_activas = (
            None if modelo in self.modelos_sin_herramientas else definiciones
        )
        llamadas = 0

        while True:
            try:
                respuesta = self.motor_ia(historial, herramientas_activas)
            except HTTPError as error:
                cuerpo = error.read()
                if error.code == 400 and b"does not support tools" in cuerpo:
                    if modelo is not None:
                        self.modelos_sin_herramientas.add(modelo)
                    herramientas_activas = None
                    respuesta = self.motor_ia(historial, None)
                else:
                    error.fp = BytesIO(cuerpo)
                    raise
            self.ultima_respuesta = respuesta
            mensaje = respuesta.get("message")
            if not isinstance(mensaje, dict):
                raise AgentError("Ollama devolvió una respuesta de agente no válida.")

            llamadas_herramienta = mensaje.get("tool_calls", [])
            if not llamadas_herramienta:
                contenido = mensaje.get("content", "")
                if not isinstance(contenido, str):
                    raise AgentError("Ollama devolvió una respuesta de texto no válida.")
                return contenido
            if not isinstance(llamadas_herramienta, list):
                raise AgentError("Ollama devolvió llamadas de herramientas no válidas.")
            if llamadas + len(llamadas_herramienta) > MAX_TOOL_CALLS:
                raise AgentError("El agente superó el límite de llamadas a herramientas.")

            historial.append(mensaje)
            for llamada in llamadas_herramienta:
                if not isinstance(llamada, dict):
                    raise AgentError("Ollama devolvió una llamada de herramienta no válida.")
                funcion = llamada.get("function")
                if not isinstance(funcion, dict):
                    raise AgentError("Ollama devolvió una función de herramienta no válida.")
                nombre = funcion.get("name")
                argumentos = funcion.get("arguments", {})
                herramienta = self.herramientas.get(nombre) if isinstance(nombre, str) else None
                if herramienta is None:
                    raise AgentError(f"Ollama solicitó una herramienta no registrada: {nombre!r}.")
                if not isinstance(argumentos, dict):
                    raise AgentError(f"Argumentos no válidos para la herramienta {nombre!r}.")

                resultado = herramienta["funcion"](argumentos)
                historial.append(
                    {"role": "tool", "tool_name": nombre, "content": resultado}
                )
                llamadas += 1
