"""Fabrique l'audio de chaque édition (days/AAAA-MM-JJ/day.json -> journal.mp3) et met à jour index.json."""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAYS = os.path.join(ROOT, "days")
VOICES = ["bm_george", "bf_emma", "bm_lewis", "bf_isabella"]
SR = 24000

def silence(s): return np.zeros(int(SR * s), dtype=np.float32)

def script(day):
    parts = [(VOICES[1], day.get("intro") or f"Good morning. Here is your English news briefing.")]
    for i, it in enumerate(day["items"]):
        v = VOICES[i % len(VOICES)]
        parts.append((v, it["title"] + "."))
        for p in [p for p in it["text"].split("\n\n") if p.strip()]:
            parts.append((v, p.strip()))
        parts.append((None, 1.2))
    parts.append((VOICES[1], day.get("outro") or "That's all for today. Have a good day, and keep practising your English."))
    return parts

def build(kokoro, path):
    day = json.load(open(os.path.join(path, "day.json")))
    audio = [silence(0.5)]
    for v, text in script(day):
        if v is None:
            audio.append(silence(text)); continue
        lang = "en-gb" if v.startswith("b") else "en-us"
        a, sr = kokoro.create(text, voice=v, speed=1.0, lang=lang)
        audio += [a.astype(np.float32), silence(0.45)]
    wav = os.path.join(path, "tmp.wav")
    sf.write(wav, np.concatenate(audio), SR)
    out = os.path.join(path, "journal.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-ac", "1", "-ar", "24000", "-b:a", "48k", out], check=True)
    os.remove(wav)
    print("audio", path, flush=True)

def duration(mp3):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3], capture_output=True, text=True)
    try: return round(float(r.stdout.strip()))
    except ValueError: return 0

def main():
    todo = [d for d in sorted(os.listdir(DAYS)) if re.match(r"\d{4}-\d{2}-\d{2}$", d)
            and os.path.exists(os.path.join(DAYS, d, "day.json")) and not os.path.exists(os.path.join(DAYS, d, "journal.mp3"))]
    if todo:
        from kokoro_onnx import Kokoro
        kokoro = Kokoro(sys.argv[1], sys.argv[2])
        for d in todo: build(kokoro, os.path.join(DAYS, d))
    index = []
    for d in sorted(os.listdir(DAYS), reverse=True)[:30]:
        p = os.path.join(DAYS, d)
        if not os.path.exists(os.path.join(p, "journal.mp3")): continue
        day = json.load(open(os.path.join(p, "day.json")))
        index.append({"date": d, "title": day.get("title", ""), "themes": [i["theme"] for i in day["items"]],
                      "audio": f"days/{d}/journal.mp3", "data": f"days/{d}/day.json", "duration": duration(os.path.join(p, "journal.mp3"))})
    json.dump({"updated": index[0]["date"] if index else "", "days": index}, open(os.path.join(ROOT, "index.json"), "w"), ensure_ascii=False, indent=1)
    print("index", len(index))

if __name__ == "__main__":
    main()
