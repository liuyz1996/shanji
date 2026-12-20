"""Check visual review deliverables without launching a browser or the desktop app.

Requires pypdf, Pillow and the pdftoppm executable. Only the specified
artifacts and the visual review sources are opened.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image
from pypdf import PdfReader

from pack import HERE, SKETCHES, build


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def metadata():
    source=(HERE/"palettes.js").read_text(encoding="utf-8")

    def read(name):
        fragment=source.split(f"const {name} = ",1)[1]
        return json.JSONDecoder().raw_decode(fragment)[0]

    return [read(name) for name in ("THEMES", "SCENES", "TOKENS", "REFERENCES")]


def plate_names(themes, scenes):
    titles=[s["name"] for s in scenes]
    titles.extend(t["id"]+" · "+t["name"] for t in themes)
    titles.extend(["中文与图标","色号一览","材质与字阶","视觉参考"])
    return titles


def check_pdf(path, titles, themes, tokens, refs):
    book=PdfReader(str(path))
    require(len(book.pages)==len(titles),"Incorrect PDF length")
    for i, (page, heading) in enumerate(zip(book.pages,titles),start=1):
        text=page.extract_text()
        require(text.strip().startswith(heading),f"Incorrect page title {i}")
        require("\ufffd" not in text,f"Missing text glyph on page {i}")
        require((float(page.mediabox.width),float(page.mediabox.height))==(1080,810),
                f"Unexpected paper size on page {i}")
        if heading=="色号一览":
            values=re.findall(r"#[0-9A-F]{6}",text)
            expected=[theme[key] for key,_ in tokens for theme in themes]
            require(values==expected,"PDF color values changed or were reordered")
    links={annot.get_object().get("/A",{}).get("/URI") for annot in book.pages[-1]["/Annots"]}
    expected={source[k] for source in refs for k in ("url","img")}
    require(links==expected,"Reference links differ from the comparison page")
    print(len(titles),"pages, verified titles, color codes and",len(links),"links")


def check_swatches(file, themes, tokens, scale):
    # Sample the centers of the six columns and 16 rows, away from rounded
    # corners, labels and anti-aliased edges. This validates the rendered pixels.
    with Image.open(file) as picture:
        require(picture.width/picture.height==4/3,"Expected 4:3 color table")
        for i, theme in enumerate(themes):
            for j, (key,name) in enumerate(tokens):
                x=round((330+246.46*i)*picture.width/1800*scale)
                y=round((254+63.78*j)*picture.height/1350*scale)
                rgb=picture.getpixel((x,y))[:3]
                actual="#"+"".join(f"{c:02X}" for c in rgb)
                require(actual==theme[key],f"{file.name} {theme['id']} {name} {actual} vs {theme[key]}")
    print(file.name, len(themes)*len(tokens), "rendered swatches verified")


def check_posters(folder,titles,themes,tokens):
    sizes=Counter()
    images=set()
    for i, name in enumerate(titles,1):
        file=folder/f"{i:02d}-{name}.png"
        with Image.open(file) as image:
            require(image.format=="PNG" and image.width>=1440 and image.width*3==image.height*4,file.name)
            sizes[image.size]+=1
            image.verify()
        images.add(sha256(file.read_bytes()).digest())
        if name=="色号一览":
            check_swatches(file,themes,tokens,1)
    require(len(images)==len(titles) and len(sizes)==1,"Duplicate or mismatched posters")
    print("PNG sizes",dict(sizes))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html",type=Path)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("posters",type=Path)
    args=parser.parse_args()
    themes,scenes,tokens,refs=metadata()
    titles=plate_names(themes,scenes)
    page=args.html.read_bytes()
    require(page==build(),"HTML delivery is out of date")
    require(page.count(b"data:image/png;base64,")==len(SKETCHES),"Missing concept art")
    require(b"data:font/woff2;base64," in page and b"SIL OPEN FONT LICENSE" in page,"Font or license missing")
    print("Offline HTML matches source, including artwork and licensed font")
    check_pdf(args.pdf,titles,themes,tokens,refs)
    check_posters(args.posters,titles,themes,tokens)
    n=titles.index("色号一览")+1
    with TemporaryDirectory(prefix="Shanji-Palette-") as work:
        prefix=Path(work)/"table"
        subprocess.run(["pdftoppm","-f",str(n),"-l",str(n),"-singlefile","-png",
                        "-scale-to","1800",str(args.pdf),str(prefix)],check=True)
        check_swatches(prefix.with_suffix(".png"),themes,tokens,.978)


if __name__=="__main__":
    main()
