"""Renderiza Reels próprios a partir de roteiros editoriais validados."""
import json, re, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W,H=1080,1920
NAVY="#14283F"; GOLD="#FFC107"; WHITE="#FFFFFF"; MUTED="#C9D5E2"
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def wrapped(draw, s, font, width):
    lines=[]; line=""
    for word in s.split():
        cand=(line+" "+word).strip()
        if draw.textlength(cand,font=font)>width:
            if not line: raise ValueError("Palavra excede largura")
            lines.append(line); line=word
        else: line=cand
    if line: lines.append(line)
    return lines
def block(draw,text,y,size,bold,fill,max_lines):
    font=ImageFont.truetype(BOLD if bold else FONT,size)
    lines=wrapped(draw,text,font,820)
    if len(lines)>max_lines: raise ValueError("Texto excede limite de linhas")
    for line in lines:
        draw.text((100,y),line,font=font,fill=fill)
        y+=int(size*1.25)
    return y
# Kokoro-82M (Apache-2.0), voz feminina pf_dora, português brasileiro.
_pipeline=None
def make_voice(text, i, td):
    global _pipeline
    import numpy as np
    import soundfile as sf
    if not isinstance(text,str) or not text.strip() or len(text)>180:
        raise ValueError("Narração ausente ou longa")
    if _pipeline is None:
        import torch
        from kokoro import KPipeline
        torch.set_num_threads(2)
        _pipeline=KPipeline(lang_code="p",repo_id="hexgrad/Kokoro-82M",device="cpu")
    raw=td/f"voice-{i}.wav"
    out=td/f"voice-pad-{i}.wav"
    chunks=[audio.detach().cpu().numpy() if hasattr(audio,"detach") else np.asarray(audio) for _,_,audio in _pipeline(text,voice="pf_dora",speed=0.98) if audio is not None]
    if not chunks: raise ValueError("Sem áudio neural")
    samples=np.concatenate(chunks)
    dur=len(samples)/24000
    if dur<0.6 or not np.isfinite(samples).all() or np.max(np.abs(samples))<0.01:
        raise ValueError("Áudio inválido")
    sf.write(raw,samples,24000,subtype="PCM_16")
    # Duração adaptada à fala, sem acelerar para caber em cinco segundos.
    seconds=max(5, int(np.ceil(dur+0.45)))
    if seconds>9: raise ValueError("Encurte a frase para manter o ritmo")
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(raw),"-af",f"highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=7,adelay=180,apad,atrim=duration={seconds}","-ar","44100","-ac","1",str(out)],check=True)
    return out,seconds

def target_for(p):
    return Path("media")/(p.stem+"-dora.mp4")

def render(p):
    obj=json.loads(p.read_text(encoding="utf-8"))
    ident=obj["id"]
    if not re.fullmatch(r"[a-z0-9-]{1,80}",ident) or p.stem!=ident: raise ValueError("ID inválido")
    scenes=obj["scenes"]
    if len(scenes)!=5: raise ValueError("Esperadas 5 cenas")
    out=target_for(p); out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); clips=[]; voices=[]; durations=[]
        for i,s in enumerate(scenes):
            im=Image.new("RGB",(W,H),NAVY); d=ImageDraw.Draw(im)
            d.rectangle((0,0,W,25),fill=GOLD)
            d.text((100,260),"SOS DOM GABRIEL",font=ImageFont.truetype(BOLD,62),fill=GOLD)
            d.text((100,350),"SP-300  •  MOBILIDADE E SEGURANÇA",font=ImageFont.truetype(FONT,31),fill=MUTED)
            d.rounded_rectangle((100,465,460,530),radius=20,fill=GOLD)
            d.text((125,479),"UTILIDADE PÚBLICA",font=ImageFont.truetype(BOLD,29),fill=NAVY)
            y=block(d,s["title"],660,90,True,WHITE,4)
            y+=70
            if block(d,s["body"],y,55,False,MUTED,6)>1500: raise ValueError("Texto fora da área segura")
            for n in range(5):
                x=100+n*170; d.rounded_rectangle((x,1510,x+145,1525),radius=6,fill=GOLD if n<=i else "#526579")
            d.text((100,1580),"@sosdomgabriel",font=ImageFont.truetype(BOLD,46),fill=GOLD)
            d.text((100,1644),"Jundiaí • Itupeva • Cabreúva",font=ImageFont.truetype(FONT,35),fill=WHITE)
            png=td/f"{i}.png"; im.save(png)
            clip=td/f"{i}.mp4"
            voice,seconds=make_voice(s["narration"], i, td)
            voices.append(voice); durations.append(seconds)
            subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-loop","1","-i",str(png),"-t",str(seconds),"-r","30","-vf","scale=1620:2880,zoompan=z='1+0.025*on/149':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30,fade=t=in:st=0:d=0.18,fade=t=out:st="+str(seconds-0.2)+":d=0.2","-c:v","libx264","-threads","2","-preset","fast","-crf","25","-pix_fmt","yuv420p",str(clip)],check=True)
            clips.append(clip)
        manifest=td/"clips.txt"; manifest.write_text("".join("file '"+str(c)+"'\n" for c in clips))
        audio_manifest=td/"voices.txt"
        audio_manifest.write_text("".join("file '"+str(c)+"'\n" for c in voices))
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(manifest),"-f","concat","-safe","0","-i",str(audio_manifest),"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","128k","-af","apad","-t",str(sum(durations)),"-movflags","+faststart",str(out)],check=True)
    meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)]))
    v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    assert (v["width"],v["height"],v["codec_name"])==(1080,1920,"h264")
    assert 25<=sum(durations)<=40
    assert abs(float(meta["format"]["duration"])-sum(durations))<0.5
    assert out.stat().st_size<20_000_000
    a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
    assert a["codec_name"]=="aac"
    assert float(a.get("duration","0"))>=sum(durations)-0.5
    print(json.dumps({"file":str(out),"bytes":out.stat().st_size,"duration":meta["format"]["duration"],"width":v["width"],"height":v["height"],"codec":v["codec_name"],"fps":v["avg_frame_rate"],"audio":a["codec_name"],"narration":"pt-BR Kokoro pf_dora"}))
if __name__=="__main__":
    for p in sorted(Path("reels").glob("*.json")):
        out=target_for(p)
        if not out.exists(): render(p)
