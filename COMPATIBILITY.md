# Platform compatibility

The core skill uses the portable Agent Skills folder format: a directory with one SKILL.md manifest and supporting references, workflows, templates and scripts. Installation and tool access vary by host.

## OpenAI Codex

For a project-level installation, place the skill in:

    .agents/skills/animated-video-studio/

For a user-level installation:

    ~/.agents/skills/animated-video-studio/

Run the included installer:

    python scripts/package_skill.py --install codex --scope project --target-root /path/to/project
    python scripts/package_skill.py --install codex --scope user

Codex discovers repo-local skills from .agents/skills. Start a new Codex session after installation.

## Claude Code

For a project-level installation, place the skill in:

    .claude/skills/animated-video-studio/

For a user-level installation:

    ~/.claude/skills/animated-video-studio/

Run:

    python scripts/package_skill.py --install claude --scope project --target-root /path/to/project
    python scripts/package_skill.py --install claude --scope user

Start a new Claude Code session after installation.

## ChatGPT

The included packaging script creates a ZIP with one top-level animated-video-studio folder:

    python scripts/package_skill.py

Where Skills upload is available, open Skills, select Add, then Upload from your computer and choose the ZIP. Skill availability, upload and sharing controls depend on account and workspace eligibility.

If the Skills interface is not available, use SKILL.md as Project instructions or custom GPT instructions and attach the relevant reference, workflow and template files as knowledge. Uploading a ZIP to a regular chat does not by itself install a reusable Skill.

## Runtime and verification

The utility scripts target Python 3.10 or newer. Automated unit tests are configured for Python 3.10, 3.11, 3.12 and 3.13. Video assembly requires FFmpeg available on PATH. Audio level adjustment optionally requires pydub and FFmpeg.

The CI workflow checks Python syntax, unit tests, packaging and FFmpeg media assembly using temporary synthetic clips. It does not verify third-party provider integrations or real-world generation quality.

Image/video generation, voice generation, local code execution, rendering and YouTube upload require compatible tools, permissions and (where applicable) API credentials. Do not assume an integration exists until verified.
