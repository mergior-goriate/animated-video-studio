"""Extract structural cues only. Never emit reference phrases into a creative brief."""
import re

RULES = {
    "mystery": r"mistério|enigma|problema|mystery|problem|desconhecid",
    "suspense": r"mas\b|até que|porém|e se\b|what if|however|but\b",
    "revelation": r"descobr|revel|afinal|a pista|a resposta|because|turns out|found",
    "surprise": r"surpre|inesperad|impossível|incrível|unexpected|surpris|!",
    "conclusion": r"portanto|conclu|em suma|por isso|in short|therefore|finalmente",
    "cta": r"inscrev|subscrev|coment|partilh|subscribe|follow|deixa o teu",
}


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", text) if s.strip()]


def seconds(stamp):
    h, m, s = stamp.replace(",", ".").split(":")
    return int(h)*3600 + int(m)*60 + float(s)


def analyze(text):
    if not text.strip():
        return {"status": "unavailable", "pattern": []}
    cues = []
    if "-->" in text:
        for block in re.split(r"\n\s*\n", text.strip()):
            match = re.search(r"(\d\d:\d\d:\d\d[,.]\d+) --> (\d\d:\d\d:\d\d[,.]\d+).*\n(.+)",
                              block)
            if not match:
                continue
            start, end = map(seconds, match.groups()[:2])
            if end <= start:
                raise ValueError("Invalid subtitle interval")
            cues.append((block[match.start(3):], start, end))
        if not cues:
            raise ValueError("No readable SRT cues")
    else:
        cues = [(s, None, None) for s in sentences(text)]
    units, pattern = [], set()
    previous = None
    for index, (s, start, end) in enumerate(cues):
        labels = [key for key, regex in RULES.items() if re.search(regex, s, re.I)]
        if "?" in s:
            labels.append("question")
        if index == 0:
            labels.append("hook_candidate")
        if index == len(cues)-1:
            labels.append("ending")
        count = len(s.split())
        item = {"index": index, "words": count, "questions": s.count("?"),
                "estimated_roles": labels or ["development"]}
        if start is not None:
            rate = round(count * 60 / (end-start))
            item.update(start=start, end=end, estimated_wpm=rate)
            if previous and abs(rate-previous) > previous*.3:
                item["pace_change"] = "faster" if rate > previous else "slower"
            previous = rate
        units.append(item)
        pattern.update(item["estimated_roles"])
    return {"status": "heuristic_pt_en", "units": units, "pattern": sorted(pattern),
            "estimated_intro": "question" if units[0]["questions"] else "statement",
            "question_count": text.count("?")}


def brief(report, topic):
    """Use aggregate cues, never transcript text or the reference event order."""
    narrative = report["narrative"]
    beats = set(narrative["pattern"])
    opening = "uma pergunta concreta" if "question" in beats else "uma imagem intrigante"
    device = "uma previsão e uma experiência" if "revelation" in beats else "duas hipóteses"
    title = topic.strip()
    if not title.endswith(("?", "!", ".")):
        title += "."
    return (f"Escreve para o MindCurioso em português sobre {title} Abre com {opening}. "
            f"Cria uma explicação original a partir de {device}. Resolve a dúvida com "
            "factos verificados e fontes independentes. Evita frases, personagens e a sequência "
            "de acontecimentos da referência. Termina com uma nova pergunta. Devolve JSON "
            "para shot_planner com project.title, project.language e scenes com id, narration, "
            "source_ids, visual_description, camera_movement e technique. Marca incertezas.")
