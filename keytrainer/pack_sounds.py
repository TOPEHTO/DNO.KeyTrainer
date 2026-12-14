"""Генератор оригинальных звуковых ресурсов пакета."""
import math
import struct
import wave
from pathlib import Path

PACKS={"Спокойный":(1,.9),"Классический":(1.15,.8),"Комический":(.7,1.4),"Ретро":(.85,.7),"Электронный":(1.4,.6),"Школьный":(.92,.65)}
NOTES={"ok":[620],"error":[220,170],"finish":[440,554,659],"start":[350,440],"streak":[250,210,165],
       "record":[523,659,784],"level":[392,494,587,784],"time":[440,330],"launch":[392,523]}


def generate(folder):
    for idx,(pack,(pitch,length)) in enumerate(PACKS.items()):
        dest=folder/str(idx)
        dest.mkdir(exist_ok=True,parents=True)
        for name,tones in NOTES.items():
            size=int(1500*length)
            with wave.open(str(dest/(name+".wav")),"w") as w:
                w.setparams((1,2,22050,0,"NONE",""))
                for hz in tones:
                    w.writeframes(b"".join(struct.pack("<h",round(3500*(math.sin(i*hz*pitch*2*math.pi/22050)+.1*math.sin(i*hz*4*math.pi/22050))*math.sin(math.pi*i/size)**2)) for i in range(size)))


if __name__=="__main__":
    generate(Path(__file__).parent/"sounds")
