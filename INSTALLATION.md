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

## Google Gemini CLI

Project installation:

    python scripts/package_skill.py --install gemini --scope project --target-root /path/to/your/project

User-level installation:

    python scripts/package_skill.py --install gemini --scope user

Gemini CLI discovers project skills in .agents/skills/ and .gemini/skills/, and user skills in ~/.gemini/skills/ (also ~/.agents/skills/). Start a new Gemini CLI session and check the available skills.

## Google Antigravity

Project/workspace installation:

    python scripts/package_skill.py --install antigravity --scope project --target-root /path/to/your/project

User-level installation:

    python scripts/package_skill.py --install antigravity --scope user

Antigravity discovers workspace skills in .agents/skills/ and user skills in ~/.gemini/config/skills/. The same portable SKILL.md package works in Antigravity App, IDE and CLI. Start or refresh the workspace and verify the skill in Customizations > Skills.

## Google Gemini app and AI Studio

For Gemini in the browser and Google AI Studio, use the portable ZIP or paste the relevant instructions from SKILL.md into the available Gem or system-instruction/project-instruction field. These surfaces do not share the same local skill-folder installation mechanism as Gemini CLI or Antigravity. Tool execution, media generation and deployment still depend on the capabilities and permissions of the selected Google product.

## ChatGPT

Create the upload bundle:

    python scripts/package_skill.py

The default output is dist/animated-video-studio.zip. The archive contains one top-level animated-video-studio folder with SKILL.md and its supporting resources.

Where Skills upload is available, open Skills, choose Add, then Upload from your computer and select the ZIP. Availability and installation controls depend on account and workspace eligibility.

If Skills upload is not available, use SKILL.md as the Project instructions or custom GPT instructions and attach the relevant reference/workflow/template files as knowledge. A ZIP upload to a normal chat is not the same as installing a reusable Skill.

## Manual use

You can also open SKILL.md directly in any compatible AI coding or assistant environment and ask it to follow the workflow. Tool execution, media generation and external publishing still depend on the host environment and authorized integrations.
