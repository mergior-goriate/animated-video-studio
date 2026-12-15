# Platform compatibility

The core instructions and templates are platform-neutral; installation and tool access are not.

- **Claude:** use the current skill installation/discovery mechanism supported by the Claude environment.
- **OpenAI Codex:** place the folder in a supported skills directory or repository and follow the active Codex discovery conventions.
- **ChatGPT:** adapt `SKILL.md` into Project instructions or custom GPT instructions, and attach supporting files as knowledge/reference material where supported. A local `SKILL.md` does not automatically install a native skill in every ChatGPT interface.

Image/video generation, voice generation, local code execution, rendering and YouTube upload require compatible tools, permissions and (where applicable) API credentials. Do not assume an integration exists until verified.
