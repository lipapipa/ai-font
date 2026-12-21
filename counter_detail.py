"""Render a pair of enlarged counter samples through the regular V10 pipeline."""
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import json
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from engine.advanced_generator import AdvancedConfig, generate_advanced
from engine.catalog import FONTS_DIR

def build(spec, directory):
    src = (FONTS_DIR / spec['base_font']).resolve()
    if not src.is_relative_to(FONTS_DIR.resolve()):
        raise ValueError('Недопустимый путь к шрифту')
    config = AdvancedConfig.from_dict({k:spec[k] for k in AdvancedConfig.__dataclass_fields__})
    small = directory/'sample.ttf'
    with TTFont(src) as f:
        cmap = f.getBestCmap()
        order = 'oaB8eOP6' if spec['script']=='latin' or ord('о') not in cmap else 'оаф8ВрА6oaB'
        letters = ''.join(c for c in order if ord(c) in cmap)[:4]
        if not letters:
            raise ValueError('Нет символов для сравнения')
        # Retain exactly the classifier samples, including composite dependencies.
        opts = subset.Options()
        opts.layout_features = ['*']
        cutter = subset.Subsetter(options=opts)
        cutter.populate(text=letters+'ABOeH8АВОеНoxmnp0')
        cutter.subset(f)
        f.save(small)

    def render(conf):
        result = generate_advanced(small, output_root=directory, config=conf)
        return ImageFont.truetype(BytesIO(result.read_bytes()), 270)

    base = render(replace(config, counter_scale=1.))
    target = base if config.counter_scale == 1 else render(config)
    canvas = Image.new('RGB',(1120,804),'#f6f7f9')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.load_default(size=37) if hasattr(ImageFont, 'load_default_imagefont') else ImageFont.load_default()
    changed = []
    for row,(font,factor) in enumerate(((base,1.),(target,config.counter_scale))):
        y = 8+row*400
        draw.rounded_rectangle((8,y,1112,y+388),radius=24,fill='white')
        draw.text((40,y+14),f'x {factor:.3f}',font=label,fill='#145a65')
        for col,c in enumerate(letters):
            # Stable framing even when TrueType rounding moves an edge by a pixel.
            x0,y0,x1,y1 = base.getbbox(c,anchor='ls')
            x0,y0,x1,y1 = x0-8,y0-8,x1+8,y1+8
            tile = Image.new('L',(max(1,x1-x0+8),max(1,y1-y0+8)),255)
            ImageDraw.Draw(tile).text((4-x0,4-y0),c,font=font,anchor='ls',fill=0)
            tile.thumbnail((253,294),Image.Resampling.LANCZOS)
            pos=(140+col*280-tile.width//2,y+216-tile.height//2)
            if row and canvas.crop((pos[0],pos[1]-400,pos[0]+tile.width,pos[1]-400)).convert('L').tobytes()!=tile.tobytes():
                changed.append(c)
            canvas.paste(tile,pos)
    canvas.save(directory/'detail.png')
    (directory/'info.json').write_text(json.dumps({'letters':letters,'changed':changed}),'utf8')

if __name__ == '__main__':
    build(json.loads(sys.argv[1]),Path(sys.argv[2]))
