# Installation

The repository is the editable source. Use the packaging script to create a portable bundle or install it into a supported local skill directory.

## OpenAI Codex

Project installation:

    python scripts/package_skill.py --install codex --scope project --target-root /path/to/your/project

User-level installation:

    python scripts/package_skill.py --install codex --scope user

Codex project skills are stored in .agents/skills/animated-video-studio/. User-level skills are stored in ~/.agents/skills/animated-video-studio/.

## Claude Code

Project installation:

    python scripts/package_skill.py --install claude --scope project --target-root /path/to/your/project

User-level installation:

    python scripts/package_skill.py --install claude --scope user

Claude Code project skills are stored in .claude/skills/animated-video-studio/. User-level skills are stored in ~/.claude/skills/animated-video-studio/.

The installer refuses to overwrite an existing skill directory. Back up or rename an existing installation before replacing it.

## ChatGPT

Create the upload bundle:

    python scripts/package_skill.py

The default output is dist/animated-video-studio.zip. The archive contains one top-level animated-video-studio folder with SKILL.md and its supporting resources.

Where Skills upload is available, open Skills, choose Add, then Upload from your computer and select the ZIP. Availability and installation controls depend on account and workspace eligibility.

If Skills upload is not available, use SKILL.md as the Project instructions or custom GPT instructions and attach the relevant reference/workflow/template files as knowledge. A ZIP upload to a normal chat is not the same as installing a reusable Skill.

## Manual use

You can also open SKILL.md directly in any compatible AI coding or assistant environment and ask it to follow the workflow. Tool execution, media generation and external publishing still depend on the host environment and authorized integrations.
