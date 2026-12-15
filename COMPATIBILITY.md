# Platform compatibility

The core instructions and templates are platform-neutral; installation and tool access are not.

- **Claude:** use the current skill installation/discovery mechanism supported by the Claude environment.
- **OpenAI Codex:** place the folder in a supported skills directory or repository and follow the active Codex discovery conventions.
- **ChatGPT:** adapt SKILL.md into Project instructions or custom GPT instructions, and attach supporting files as knowledge/reference material where supported. A local SKILL.md does not automatically install a native skill in every ChatGPT interface.

## Runtime

The utility scripts target Python 3.10 or newer. Automated unit tests are configured for Python 3.10, 3.11, 3.12 and 3.13. Video assembly requires FFmpeg available on PATH. Audio level adjustment optionally requires pydub and FFmpeg.

The CI workflow checks Python syntax and unit tests. It does not render real videos or verify third-party API integrations.

Image/video generation, voice generation, local code execution, rendering and YouTube upload require compatible tools, permissions and (where applicable) API credentials. Do not assume an integration exists until verified.
