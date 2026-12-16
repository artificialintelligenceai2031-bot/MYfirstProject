"""Render English voice and quiet original bell accompaniment for the six lessons."""
import json
import pathlib
import sys
import wave

import numpy as np
from piper import PiperVoice

voice = PiperVoice.load(sys.argv[1])
rate = voice.config.sample_rate


def stamp(second):
    return f"00:00:{second:02d}.000"


manifest = []
for number, (key, title, category, objective, script, question, choices, answer) in enumerate(
    json.loads(pathlib.Path("lessons.json").read_text())
):
    audio = np.zeros(rate * 20)
    subtitles = ["WEBVTT\n\n"]
    for i, sentence in enumerate(script):
        subtitles.append(f"{stamp(i*4)} --> {stamp(i*4+4)}\n{sentence}\n\n")
        sound = np.concatenate([part.audio_float_array for part in voice.synthesize(sentence)])
        assert len(sound) < rate * 3.65, sentence
        start = rate * 4 * i + rate // 4
        audio[start:start + len(sound)] = sound * .71 / max(abs(sound).max(), .05)

    t = np.arange(rate) / rate
    for i in range(40):
        note = [0, 4, 7, 11, 14, 11, 7, 4, -5, 0, 4, 7, 9, 7, 4, 0][i % 16]
        a = 2 * np.pi * t * 220 * 2 ** ((number + note) / 12)
        bell = (.04 * np.sin(a) + .011 * np.sin(2.002*a)) * (1-np.exp(-80*t))*np.exp(-5*t)
        start = i * rate // 2
        audio[start:start+rate] += bell[:len(audio)-start]
    with wave.open(key+".wav","w") as output:
        output.setparams((1, 2, rate, 0, "NONE", "NONE"))
        output.writeframes((audio*32767).astype("<i2").tobytes())
    pathlib.Path("../"+key+".vtt").write_text("".join(subtitles))
    manifest.append(dict(id=key,title=title,category=category,language="en",duration_seconds=20,
        objective=objective,description=" ".join(script),video_url=key+".mp4",
        thumbnail_url=key+".jpg",subtitle_url=key+".vtt",
        quiz=dict(question=question,options=choices,answer=answer,explanation=objective)))

pathlib.Path("../videos.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+"\n")
