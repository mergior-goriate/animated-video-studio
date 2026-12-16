"""Build normalized narration and sentence cues from recordings or local synthesis."""
import argparse
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

from asset_manager import _sha256, _safe_project_file
from narrative_analyzer import sentences

PRESETS = {"pt": "pt-pt", "br": "pt", "en": "en/en-us"}
MESPEAK = """
const path=require('node:path'), fs=require('node:fs');
const [base, voice, dest]=process.argv.slice(1);
const engine=require(base);
engine.loadConfig(require(path.join(base,'src','mespeak_config.json')));
engine.loadVoice(require(path.join(base,'voices',voice+'.json')));
const wav=engine.speak(fs.readFileSync(0,'utf8'),{rawdata:'buffer', speed:150});
fs.writeFileSync(dest,Buffer.from(wav),{flag:'wx'});
"""


def synthesize(text, preset, target, mespeak=None):
    if mespeak:
        cmd = ["node", "-e", MESPEAK, str(mespeak.resolve()), PRESETS[preset], str(target)]
    else:
        cmd = ["espeak-ng", "-v", {"pt": "pt-pt", "br": "pt-br", "en": "en-us"}[preset],
               "-s", "150", "-w", str(target), "--stdin"]
    subprocess.run(cmd, input=text.encode(), check=True, timeout=60)


def prepare(spec, dest, mespeak=None):
    config = json.loads(spec.read_text(encoding="utf-8"))
    if config.get("voice_authorized") is not True or config.get("clone"):
        raise ValueError("Require authorized speech. Cloning is unsupported")
    speed, pause = config.get("speed", 1), config.get("pause", .25)
    if not .5 <= speed <= 2 or not 0 <= pause <= 10:
        raise ValueError("Speed must be 0.5–2 and pause 0–10 seconds")
    lines = sentences(config["text"])
    files = config.get("recordings")
    preset = config.get("preset", "pt")
    if not lines or len(lines) > 200 or preset not in PRESETS or any(len(s) > 4000 for s in lines):
        raise ValueError("Provide 1–200 sentences and a supported voice preset")
    if files is not None and (not isinstance(files, list) or len(files) != len(lines)):
        raise ValueError("Supply one recording per sentence")
    dest.mkdir(parents=True)
    cues, rate = [], 24000
    with tempfile.TemporaryDirectory() as tmp, wave.open(str(dest/"voice.wav"), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", ""))
        for i, line in enumerate(lines):
            if files is not None:
                source = _safe_project_file(spec.parent, files[i])
            else:
                source = Path(tmp)/f"{i}.wav"
                synthesize(line, preset, source, mespeak)
            proc = subprocess.run([
                "ffmpeg", "-nostdin", "-hide_banner", "-protocol_whitelist", "file", "-i", str(source),
                "-af", f"atempo={speed},loudnorm=I=-18:TP=-2:LRA=8,silencedetect=n=-45dB:d=0.25",
                "-t", "600", "-ar", str(rate), "-ac", "1", "-f", "s16le", "-"
            ], capture_output=True, check=True)
            if not proc.stdout or len(proc.stdout) >= 600*rate*2:
                raise ValueError("Use a nonempty recording shorter than ten minutes per sentence")
            start = out.tell()/rate
            out.writeframes(proc.stdout)
            cues.append({"text": line, "source_sha256": _sha256(source), "start": start,
                         "end": out.tell()/rate, "silence_offsets": re.findall(
                             r"silence_(start|end): ([\d.]+)", proc.stderr.decode(errors="replace"))})
            if i+1 < len(lines):
                out.writeframes(b"\0\0"*round(rate*pause))
        result = {"provider": "import" if files else "mespeak" if mespeak else "espeak-ng",
                  "seconds": out.tell()/rate, "cues": cues}
    (dest/"cues.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--mespeak", type=Path, help="Trusted local installation of the mespeak Node package")
    args = p.parse_args()
    try:
        print(prepare(args.spec, args.dest, args.mespeak)["seconds"])
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        p.error(str(exc))
