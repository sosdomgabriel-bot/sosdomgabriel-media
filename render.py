"""Gera uma arte original a partir de um JSON editorial, sem dados privados."""
import argparse
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

NAVY = "#14283F"
YELLOW = "#FFC107"
WHITE = "#FFFFFF"
GRAY = "#DDE5ED"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size)

def wrap(draw, text, f, width):
    lines = []
    for para in text.splitlines():
        line = ""
        for word in para.split():
            if draw.textlength(word, font=f) > width:
                raise ValueError("Palavra maior que a largura da arte")
            candidate = (line + " " + word).strip()
            if line and draw.textlength(candidate, font=f) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return lines

def block(draw, text, y, size, color, max_lines, bold=False):
    f = font(size, bold)
    lines = wrap(draw, text, f, 900)
    if len(lines) > max_lines:
        raise ValueError("Texto longo demais para o modelo")
    for line in lines:
        draw.text((90,y),line,font=f,fill=color)
        y += int(size*1.34)
    return y

def render(data):
    slug = data["id"]
    if not re.fullmatch(r"[a-z0-9-]{1,80}", slug):
        raise ValueError("ID inválido")
    kind = data["format"]
    if kind not in ("story","feed"):
        raise ValueError("Formato inválido")
    w,h = 1080, 1920 if kind == "story" else 1350
    img = Image.new("RGB",(w,h),NAVY)
    d = ImageDraw.Draw(img)
    top = 240 if kind == "story" else 72
    d.rectangle((90,top,990,top+13),fill=YELLOW)
    d.text((90,top+40),"SOS DOM GABRIEL",font=font(58,True),fill=WHITE)
    d.text((90,top+116),"SP-300 | Mobilidade e segurança viária",font=font(32),fill=GRAY)
    y=top+210
    d.rounded_rectangle((90,y,990,y+76),radius=14,fill=YELLOW)
    label = data["category"].upper()
    if d.textlength(label,font=font(38,True))>840:
        raise ValueError("Categoria muito longa")
    d.text((116,y+12),label,font=font(38,True),fill=NAVY)
    y=block(d,data["headline"],y+125,62,WHITE,4,True)+35
    y=block(d,data["body"],y,40,WHITE,6)+36
    footer_top=h-(350 if kind=="story" else 230)
    if y>footer_top:
        raise ValueError("Conteúdo excede área segura")
    d.line((90,footer_top,990,footer_top),fill=YELLOW,width=5)
    y=block(d,data["date"]+" | "+data["location"],footer_top+25,30,GRAY,2)
    y=block(d,"Fonte: "+data["source"],y+12,28,GRAY,2)
    if y+50>h-(115 if kind=="story" else 20):
        raise ValueError("Rodapé excede margem")
    d.text((90,y+12),"@sosdomgabriel",font=font(34,True),fill=YELLOW)
    out=Path("media")/(slug+".png")
    out.parent.mkdir(exist_ok=True)
    img.save(out,optimize=True)
    return out

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("input",type=Path)
    args=parser.parse_args()
    print(render(json.loads(args.input.read_text(encoding="utf-8"))))
