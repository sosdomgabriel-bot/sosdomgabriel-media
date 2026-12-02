"""Renderiza Reels próprios a partir de roteiros editoriais validados."""
import json, re, subprocess, tempfile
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
def render(p):
    obj=json.loads(p.read_text(encoding="utf-8"))
    ident=obj["id"]
    if not re.fullmatch(r"[a-z0-9-]{1,80}",ident) or p.stem!=ident: raise ValueError("ID inválido")
    scenes=obj["scenes"]
    if len(scenes)!=5: raise ValueError("Esperadas 5 cenas")
    out=Path("media")/(ident+".mp4"); out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); clips=[]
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
            subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-loop","1","-i",str(png),"-t","5","-r","30","-vf","fade=t=in:st=0:d=0.18,fade=t=out:st=4.8:d=0.2","-c:v","libx264","-threads","2","-preset","fast","-crf","25","-pix_fmt","yuv420p",str(clip)],check=True)
            clips.append(clip)
        manifest=td/"clips.txt"; manifest.write_text("".join("file '"+str(c)+"'\n" for c in clips))
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(manifest),"-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-c:v","copy","-c:a","aac","-b:a","64k","-shortest","-movflags","+faststart",str(out)],check=True)
    meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)]))
    v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    assert (v["width"],v["height"],v["codec_name"])==(1080,1920,"h264")
    assert 24.5<=float(meta["format"]["duration"])<=25.5
    assert out.stat().st_size<20_000_000
    print(json.dumps({"file":str(out),"bytes":out.stat().st_size,"duration":meta["format"]["duration"],"width":v["width"],"height":v["height"],"codec":v["codec_name"],"fps":v["avg_frame_rate"]}))
if __name__=="__main__":
    for p in sorted(Path("reels").glob("*.json")):
        out=Path("media")/(p.stem+".mp4")
        if not out.exists(): render(p)
