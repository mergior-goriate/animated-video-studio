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

## Google Gemini CLI

Project skill location:

    .agents/skills/animated-video-studio/

User skill location:

    ~/.gemini/skills/animated-video-studio/

Install with:

    python scripts/package_skill.py --install gemini --scope project --target-root /path/to/project
    python scripts/package_skill.py --install gemini --scope user

Gemini CLI also recognises the .gemini/skills/ and ~/.agents/skills/ aliases. A skill is loaded on demand; GEMINI.md is a separate persistent-context mechanism.

## Google Antigravity

Workspace skill location:

    .agents/skills/animated-video-studio/

Global skill location:

    ~/.gemini/config/skills/animated-video-studio/

Install with:

    python scripts/package_skill.py --install antigravity --scope project --target-root /path/to/project
    python scripts/package_skill.py --install antigravity --scope user

This folder format is supported by Antigravity App, IDE and CLI. Antigravity rules such as AGENTS.md or GEMINI.md are separate from reusable multi-step skills.

## Gemini web app and Google AI Studio

Use SKILL.md as reusable instruction content or upload the portable ZIP where the product interface supports files/instructions. This is a manual adaptation, not native local-skill installation. Do not assume local scripts, shell access, FFmpeg, MCP servers or provider APIs are available in browser-based Gemini or AI Studio.

## ChatGPT

The included packaging script creates a ZIP with one top-level animated-video-studio folder:

    python scripts/package_skill.py

Where Skills upload is available, open Skills, select Add, then Upload from your computer and choose the ZIP. Skill availability, upload and sharing controls depend on account and workspace eligibility.

If the Skills interface is not available, use SKILL.md as Project instructions or custom GPT instructions and attach the relevant reference, workflow and template files as knowledge. Uploading a ZIP to a regular chat does not by itself install a reusable Skill.

## Runtime and verification

The utility scripts target Python 3.10 or newer. Automated unit tests are configured for Python 3.10, 3.11, 3.12 and 3.13. Video assembly requires FFmpeg available on PATH. Audio level adjustment optionally requires pydub and FFmpeg.

The CI workflow checks Python syntax, unit tests, packaging and FFmpeg media assembly using temporary synthetic clips. It does not verify third-party provider integrations or real-world generation quality.

Image/video generation, voice generation, local code execution, rendering and YouTube upload require compatible tools, permissions and (where applicable) API credentials. Do not assume an integration exists until verified.
