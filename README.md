<<<<<<< HEAD
# H.A.M.I.T.O.N. — Local AI Assistant

\<p align="center">
&#x20; \<strong>Human Assistant for Management, Intelligence, Technology, Organization and Networking\</strong>
\</p>

\<p align="center">   Asistente personal de inteligencia artificial ejecutado localmente, diseñado para integrar conversación, memoria, conocimiento y herramientas en una arquitectura modular. \</p>

\<p align="center">   \<img src="interface/HAMILTON.png" alt="H.A.M.I.T.O.N. Logo" width="180"> \</p>

\<p align="center">   \<strong>Python · Ollama · PyTorch · SQLite · Tkinter\</strong> \</p>

---

## 1. Sobre el proyecto

**H.A.M.I.T.O.N.** es un proyecto de desarrollo de un asistente personal de inteligencia artificial que busca ofrecer una experiencia de interacción contextual, persistente y adaptable, priorizando la ejecución local y el control del usuario sobre sus datos.

El proyecto utiliza modelos de lenguaje ejecutados mediante **Ollama**, evitando depender de una API comercial de inteligencia artificial para el procesamiento principal de las conversaciones.

Su arquitectura está organizada en módulos independientes que permiten desarrollar progresivamente capacidades de percepción, memoria, razonamiento, interacción y ejecución de herramientas.

H.A.M.I.T.O.N. no pretende ser simplemente una interfaz para conversar con un modelo de lenguaje. Su objetivo es evolucionar hacia un sistema integrado capaz de comprender contexto, conservar información relevante y asistir al usuario en diferentes tareas.

## 2. Objetivos del proyecto

- Desarrollar un asistente de IA con ejecución local.
- Implementar memoria conversacional y memoria personal persistente.
- Incorporar mecanismos de recuperación de conocimiento documental.
- Integrar interfaces de interacción gráfica y por voz.
- Desarrollar una arquitectura modular y extensible.
- Incorporar herramientas para facilitar tareas de desarrollo de software.
- Mantener el control del usuario sobre la información almacenada.

## 3. Características actuales

| Módulo                     | Funcionalidad                                                         |
| -------------------------- | --------------------------------------------------------------------- |
| Inteligencia artificial    | Conversación mediante modelos locales de Ollama.                      |
| Interfaz gráfica           | Panel de control e interacción desarrollado con Tkinter.              |
| Memoria conversacional     | Persistencia local del historial mediante SQLite.                     |
| Memoria personal           | Almacenamiento y recuperación de información explícitamente guardada. |
| Base de conocimiento       | Importación y búsqueda de documentos Markdown y TXT.                  |
| Búsqueda web               | Recuperación de información externa para contextualizar respuestas.   |
| Reconocimiento de voz      | Entrada de voz mediante micrófono y reconocimiento de Google.         |
| Síntesis de voz            | Generación de audio mediante Edge TTS.                                |
| Herramientas de desarrollo | Creación de proyectos Git y repositorios privados en GitHub.          |
| Diagnóstico                | Comprobación del entorno Python, PyTorch, CUDA y Ollama.              |

## 4. Arquitectura

El proyecto sigue una organización modular para separar responsabilidades y facilitar su mantenimiento y evolución.

```text
H.A.M.I.T.O.N/
│
├── actuators/
│   └── speech/          # Síntesis y salida de voz
│
├── core/                # Núcleo y lógica de control
│
├── data/                # Datos persistentes
│
├── diagnostics/         # Diagnóstico del sistema
│
├── interface/           # Interfaz gráfica
│
├── memory/              # Memoria y conocimiento
│
├── models/              # Componentes relacionados con modelos
│
├── neural_bus/          # Comunicación entre componentes
│
├── perception/          # Entrada sensorial
│
├── tests/               # Pruebas
│
├── tools/               # Herramientas auxiliares
│
├── main.py              # Punto de entrada
├── requirements.txt     # Dependencias
└── README.md
```

### Principales componentes

- **Core:** coordina las interacciones, la configuración y la comunicación con los modelos.
- **Memory:** gestiona el historial, los datos personales y la base de conocimiento.
- **Perception:** contiene componentes relacionados con la adquisición de información, como visión y audio.
- **Actuators:** implementa mecanismos de respuesta, incluida la síntesis de voz.
- **Interface:** proporciona la interfaz gráfica de usuario.
- **Tools:** incorpora funcionalidades auxiliares para ampliar las capacidades del asistente.
- **Neural Bus:** espacio destinado a la comunicación entre componentes de la arquitectura.

## 5. Tecnologías utilizadas

| Tecnología        | Aplicación                                              |
| ----------------- | ------------------------------------------------------- |
| Python            | Lenguaje principal                                      |
| Ollama            | Ejecución de modelos de lenguaje locales                |
| PyTorch           | Diagnóstico y pruebas de aceleración GPU                |
| CUDA              | Aceleración mediante GPU NVIDIA, cuando está disponible |
| SQLite            | Persistencia de información                             |
| Tkinter           | Interfaz gráfica                                        |
| SpeechRecognition | Reconocimiento de voz                                   |
| Edge TTS          | Síntesis de voz                                         |
| Pygame            | Reproducción de audio                                   |
| aiohttp           | Comunicación asíncrona                                  |

## 6. Requisitos

- Python 3.10 o superior.
- Ollama instalado y funcionando.
- Un modelo de lenguaje compatible con Ollama.
- Memoria RAM y recursos de GPU adecuados al modelo seleccionado.
- Micrófono y dispositivo de audio para utilizar las funciones de voz.

PyTorch y CUDA son opcionales para la conversación: se utilizan en las comprobaciones del entorno y de los recursos gráficos.

## 7. Instalación

### 7.1. Clonar el repositorio

```bash
git clone https://github.com/Jesus2421/Jesus2421-Hamilton-V1.git

cd Jesus2421-Hamilton-V1
```

### 7.2. Crear un entorno virtual

Windows:

```powershell
python -m venv .venv

.venv\Scripts\activate
```

Linux:

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### 7.3. Instalar dependencias

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### 7.4. Instalar Ollama

Descargar e instalar Ollama:

[https://ollama.com/](https://ollama.com/)

A continuación, descargar un modelo local:

```bash
ollama pull qwen2.5:15b
```

El modelo predeterminado puede modificarse mediante variables de entorno.

**Nota:** el modelo debe ser compatible con los recursos de hardware disponibles. No todos los equipos pueden ejecutar cómodamente un modelo de 15B parámetros.

## 8. Ejecución

### Interfaz gráfica

```bash
python main.py
```

### Interfaz de consola

```bash
python main.py --cli
```

### Configuración del modelo

Windows PowerShell:

```powershell
$env:HAMILTON_MODEL="qwen2.5:15b"

$env:HAMILTON_OLLAMA_URL="http://localhost:11434"

python main.py
```

Linux:

```bash
export HAMILTON_MODEL="qwen2.5:15b"

export HAMILTON_OLLAMA_URL="http://localhost:11434"

python main.py
```

## 9. Comandos disponibles

H.A.M.I.T.O.N. incorpora comandos para gestionar sus diferentes funcionalidades.

| Comando              | Descripción                                 |
| -------------------- | ------------------------------------------- |
| `/ayuda`             | Muestra los comandos disponibles.           |
| `/estado`            | Consulta el modelo y el estado de conexión. |
| `/limpiar`           | Borra el historial conversacional.          |
| `/recordar <dato>`   | Guarda información personal.                |
| `/memoria`           | Consulta la memoria personal.               |
| `/olvidar <id>`      | Elimina un dato almacenado.                 |
| `/buscar <consulta>` | Realiza una búsqueda web.                   |
| `/kb ayuda`          | Muestra los comandos de conocimiento.       |
| `/proyecto <nombre>` | Inicia la creación de un proyecto Git.      |
| `/salir`             | Finaliza la sesión.                         |

### Base de conocimiento

Permite importar documentos locales y recuperar información relevante durante las conversaciones.

```text
/kb importar "C:\documentos\manual.md"

/kb listar

/kb buscar configuración del sistema

/kb borrar 1
```

Se admiten documentos `.md` y `.txt`, con un límite de 5 MB por archivo.

## 10. Privacidad y seguridad

La arquitectura prioriza el procesamiento local de las conversaciones mediante Ollama y el almacenamiento local de las memorias.

Sin embargo, algunas funcionalidades utilizan servicios externos:

- Búsqueda de información en internet.
- Reconocimiento de voz mediante Google.
- Síntesis de voz mediante Edge TTS.

Por tanto, el proyecto no debe considerarse completamente offline.

El asistente tampoco ejecuta automáticamente comandos del sistema propuestos por el modelo de lenguaje.

## 11. Estado del desarrollo

\<em>Versión inicial en desarrollo.\</em>

H.A.M.I.T.O.N. es un proyecto experimental de ingeniería de software e inteligencia artificial.

Las funcionalidades actuales constituyen la primera base funcional sobre la que se desarrollarán nuevas capacidades.

Las prioridades de evolución incluyen:

- Consolidación de la arquitectura modular.
- Evolución de los mecanismos de memoria y contexto.
- Ampliación de las capacidades de percepción.
- Desarrollo del sistema de comunicación entre módulos.
- Mejora de la independencia respecto a servicios externos.
- Incorporación progresiva de herramientas y automatizaciones.

## 12. Filosofía del proyecto

H.A.M.I.T.O.N. nace de una idea:

**Un asistente inteligente debe ser algo más que un modelo que responde preguntas.**

Debe ser un sistema capaz de conservar contexto, aprender de la interacción bajo control del usuario, utilizar herramientas y evolucionar mediante una arquitectura bien diseñada.

La inteligencia artificial debe trabajar para el usuario, no al contrario.

## 13. Autor

**Jesús Miguel Campos Correia**

Ingeniero de Sistemas | Máster en Mecatrónica

Desarrollo de software, inteligencia artificial, sistemas ciberfísicos y automatización.

- GitHub: [https://github.com/Jesus2421](https://github.com/Jesus2421)

---

*H.A.M.I.T.O.N. — A personal assistant designed to evolve.*

=======
# Jesus2421-Hamilton-V1

## Agente

En una conversación normal, Hamilton puede decidir cuándo necesita buscar
información actual en Internet. La búsqueda automática requiere un modelo de
Ollama que admita llamadas a herramientas; si el modelo no las admite, Hamilton
continúa el chat sin herramientas. También puedes buscar explícitamente con
`/buscar <consulta>`. La búsqueda automática es de solo lectura; para crear
proyectos usa `/proyecto`; para analizar la pantalla, usa `/vision` en la GUI.
Ambas acciones mantienen sus confirmaciones.
>>>>>>> develop
