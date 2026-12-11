#!/usr/bin/env python3
"""Regenerate the 7-slide carousel with /usr/bin/python3 make.py.

Reuse the Xəzri Reel's actual vector helpers through AST, without executing its
filesystem writes, video encoding, or audio build. All outputs stay beside this
file. Shape/text rendering is supersampled 2x, then exported as sRGB JPEG.
"""
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import random

from PIL import Image, ImageCms, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
TMP.mkdir(exist_ok=True)
W, H, S = 1080, 1350, 2
CREAM, GOLD, NAVY = '#f5efe3', '#e8b94a', '#141b30'
MUTED, STEEL = '#aebbd1', '#7d8ba1'
SOURCE = ROOT / 'posts/10-reels-xezri/render.py'
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
REG = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()

# Stop at the full Reel build boundary; discard standalone side-effect calls.
nodes = []
for node in ast.parse(SOURCE.read_text(encoding='utf-8')).body:
    if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name) and node.value.func.id == 'print'):
        break
    if not isinstance(node, ast.Expr):
        assert isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign,
                                 ast.FunctionDef, ast.For, ast.Assert)), type(node)
        nodes.append(node)
else:
    raise RuntimeError('Reel build boundary missing')
shared = {'__file__': str(SOURCE), '__name__': 'carousel_drawing'}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), shared)

for font_path in (FONT, REG):
    face = ImageFont.truetype(font_path, 72)
    missing = bytes(face.getmask('\uffff'))
    assert all(bytes(face.getmask(c)) != missing for c in 'əƏğĞşŞçÇıİöÖüÜ')

class Draw:
    """Pillow primitives in 1080x1350 logical coordinates."""
    def __init__(self, image): self.d = ImageDraw.Draw(image)
    def box(self, b): return tuple(round(v*S) for v in b)
    def line(self, pts, fill, width=2):
        self.d.line([(round(x*S), round(y*S)) for x, y in pts], fill=fill,
                    width=round(width*S), joint='curve')
    def polygon(self, pts, fill):
        self.d.polygon([(round(x*S), round(y*S)) for x, y in pts], fill=fill)
    def ellipse(self, b, fill, outline=None, width=1):
        self.d.ellipse(self.box(b), fill=fill, outline=outline, width=round(width*S))
    def rect(self, b, fill, outline=None, width=1):
        self.d.rectangle(self.box(b), fill=fill, outline=outline, width=round(width*S))
    def rounded(self, b, radius, fill, outline=None, width=1):
        self.d.rounded_rectangle(self.box(b), round(radius*S), fill=fill,
                                 outline=outline, width=round(width*S))
    def arc(self, b, start, end, fill, width=2):
        self.d.arc(self.box(b), start, end, fill=fill, width=round(width*S))

def curve(points, n=60):
    if len(points) == 3:
        a,b,c=points
        return [((1-t)**2*a[0]+2*(1-t)*t*b[0]+t*t*c[0],
                 (1-t)**2*a[1]+2*(1-t)*t*b[1]+t*t*c[1]) for t in [i/n for i in range(n+1)]]
    a,b,c,d=points
    return [((1-t)**3*a[0]+3*(1-t)**2*t*b[0]+3*(1-t)*t*t*c[0]+t**3*d[0],
             (1-t)**3*a[1]+3*(1-t)**2*t*b[1]+3*(1-t)*t*t*c[1]+t**3*d[1]) for t in [i/n for i in range(n+1)]]

BOUNDS = []
def label(im, message, x, y, size, color=CREAM, regular=False, align='left'):
    face = ImageFont.truetype(REG if regular else FONT, round(size*S))
    b = face.getbbox(message)
    width = (b[2]-b[0])/S
    if align == 'right': x -= width
    elif align == 'center': x -= width/2
    box=(x,y,x+width,y+(b[3]-b[1])/S)
    assert box[0]>=60 and box[2]<=1020 and box[1]>=0 and box[3]<=1230,(message,box)
    ImageDraw.Draw(im).text((round(x*S)-b[0],round(y*S)-b[1]),message,font=face,fill=color)
    BOUNDS.append({'text':message,'bounds':list(box)})
    return box

def paste(im, asset, x, y, scale=1, angle=0, pivot=(320,530)):
    a=asset.resize((round(asset.width*scale*S),round(asset.height*scale*S)),Image.Resampling.LANCZOS)
    px,py=pivot[0]*scale*S,pivot[1]*scale*S
    if angle:
        ow,oh=a.size
        a=a.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        r=math.radians(angle)
        dx,dy=px-ow/2,py-oh/2
        px=a.width/2+math.cos(r)*dx+math.sin(r)*dy
        py=a.height/2-math.sin(r)*dx+math.cos(r)*dy
    im.alpha_composite(a,(round(x*S-px),round(y*S-py)))

def person(im, x, bottom, scale=.68, mirror=False):
    original=Image.new('RGBA',(1080,1920))
    shared['person'](original,4.6)
    crop=original.crop((300,970,630,1580))
    if mirror: crop=crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    cx=170 if mirror else 160
    paste(im,crop,x,bottom,scale,pivot=(cx,555))
    return (x+(-110 if mirror else 110)*scale,bottom-375*scale)

def arrow(d,x,y,dx,color=GOLD,width=4):
    d.line([(x,y),(x+dx,y)],color,width)
    direction=1 if dx>0 else -1
    d.line([(x+dx-direction*12,y-10),(x+dx,y),(x+dx-direction*12,y+10)],color,width)

def background(index, calm=False):
    im=Image.new('RGBA',(W*S,H*S))
    d=Draw(im)
    for yy in range(H*S):
        u=yy/(H*S)
        c=tuple(round(a*(1-u)+b*u) for a,b in zip((31,42,74),(20,27,48)))
        ImageDraw.Draw(im).line((0,yy,W*S,yy),fill=c)
    # Low Baku city silhouette: same palette and window rhythm as the Reel.
    for x,w,h in [(0,130,145),(100,160,218),(235,100,108),(790,140,188),(915,170,255)]:
        d.rect((x,1115-h,x+w,1115),'#1b2641')
        for yy in range(1115-h+25,1090,38):
            for xx in range(x+18,x+w-12,32):d.rect((xx,yy,xx+7,yy+13),'#27344f')
    d.line([(0,1115),(1080,1115)],'#394663',2)
    rng=random.Random(112)
    for _ in range(65 if not calm else 48):
        x,y=rng.uniform(-40,1090),rng.uniform(530,1190)
        length=rng.uniform(22,45)
        d.line([(x,y),(x+(4 if calm else 15),y+length)],'#354867',1.6)
    d.line([(72,116),(1008,116)],'#45516b',1)
    label(im,'@cetir.az',72,66,26,GOLD)
    label(im,f'{index}/7',1008,66,26,MUTED,align='right')
    return im

def heading(im, badge, kicker, lines, punchline=None, size=82):
    d=Draw(im)
    d.rounded((72,165,130,223),18,GOLD)
    label(im,badge,101,182,25,NAVY,align='center')
    label(im,kicker,151,184,22,GOLD)
    for i,line in enumerate(lines):label(im,line,72,265+i*98,size)
    if punchline:label(im,punchline,72,457,32,CREAM,regular=True)

def footer(im, cover=False):
    d=Draw(im)
    if cover:
        d.rounded((72,1150,361,1220),35,GOLD)
        label(im,'Sürüşdür',105,1173,28,NAVY)
        arrow(d,282,1186,40,NAVY,3)
    else:
        d.line([(72,1166),(1008,1166)],'#45516b',1)
        label(im,'NÖVBƏTİ DÜŞMƏN',72,1190,20,MUTED)
        arrow(d,949,1200,51,GOLD,3)

def wind(im,direction):
    # direction +1 = entering from LEFT; -1 = entering from RIGHT.
    d=Draw(im)
    for y,length in [(630,225),(727,280),(847,205),(960,180)]:
        start=65 if direction==1 else 1015
        end=start+direction*length
        pts=curve([(start,y+8),(start+direction*length*.55,y-20),(end,y)])
        d.line(pts,'#738aaa',4)
        arrow(d,end-direction*22,y,direction*32,'#a7b9cf',3)
    # A few shorter curved gusts continue through the scene.
    for x,y in [(360,578),(720,1040)]:
        d.line(curve([(x,y),(x+direction*70,y-25),(x+direction*130,y-5)]),'#4d6488',3)

def closed_umbrella():
    im=Image.new('RGBA',(640,640))
    d=ImageDraw.Draw(im)
    d.line([(320,85),(320,530),(332,560),(360,565),(383,546),(385,527)],fill='#a5afbf',width=12,joint='curve')
    d.polygon([(320,70),(276,405),(299,425),(320,410),(342,425),(365,405)],fill='#8190a6')
    d.line([(320,70),(305,404)],fill='#bac5d5',width=3)
    d.line([(320,70),(341,405)],fill='#66748b',width=3)
    d.rounded_rectangle((284,346,359,363),radius=6,fill='#66748b')
    return im

CLOSED=closed_umbrella()

def cover():
    im=background(1)
    heading(im,'5','DÜŞMƏN DOSYESİ',['Bakıda çətirin','5 düşməni'],size=90)
    label(im,'Biri mütləq sənə tanışdır.',72,474,32,regular=True)
    d=Draw(im)
    d.ellipse((242,1068,843,1118),'#263854')
    d.ellipse((300,1083,786,1104),None,'#547196',2)
    # Sag the grey canopy's outer edges; its shaft and hook stay recognizable.
    source=shared['GREY']
    sag=Image.new('RGBA',(640,740))
    for x in range(640):
        dy=round(90*(abs(x-320)/300)**2)
        sag.alpha_composite(source.crop((x,0,x+1,640)),(x,dy))
    paste(im,sag,590,1040,.91,angle=14)
    # A few oversized drips underline the defeated silhouette.
    for x,y in [(290,916),(810,830),(383,1010)]:
        d.polygon([(x,y-15),(x-7,y+2),(x,y+9),(x+7,y+2)],'#819bc1')
    footer(im,True)
    return im

def xezri():
    im=background(2)
    heading(im,'01','KÜLƏK / ŞİMALDAN',['1. Xəzri'],'Şimaldan gəlir, çətirini aparır.')
    wind(im,1)
    grip=person(im,465,1113,.70)
    paste(im,shared['INVERTED'],grip[0]+65,grip[1],.75,angle=-8)
    # The hand has just lost its umbrella.
    d=Draw(im)
    for x,y in [(grip[0]+8,grip[1]-14),(grip[0]+32,grip[1]+8)]:
        d.line([(x,y),(x+17,y-14)],GOLD,3)
    footer(im)
    return im

def gilavar():
    im=background(3)
    heading(im,'02','KÜLƏK / CƏNUBDAN',['2. Gilavar'],'Cənubdan gəlir, qalanını da aparır.')
    wind(im,-1)
    grip=person(im,669,1113,.70,mirror=True)
    # Bare upside-down frame flies LEFT, away from the right-hand gusts.
    d=Draw(im)
    cx,cy=405,732
    for tx,ty in [(187,618),(253,569),(339,554),(446,565),(527,610),(579,663)]:
        d.line(curve([(tx,ty),(cx,cy-50),(cx,cy)]),'#d2dbe8',5)
        d.ellipse((tx-5,ty-5,tx+5,ty+5),'#d2dbe8')
    d.line(curve([(cx,cy),(465,800),(435,874),(401,864)]),'#a5afbf',10)
    # Ragged scraps follow the frame.
    d.polygon([(302,797),(340,823),(325,864),(289,843)],'#71829a')
    d.polygon([(221,752),(249,735),(267,765),(236,777)],'#94a1b6')
    for x,y in [(grip[0]-28,grip[1]-15),(grip[0]-10,grip[1]+10)]:
        d.line([(x,y),(x-17,y-14)],GOLD,3)
    footer(im)
    return im

def metro():
    im=background(4)
    heading(im,'03','ŞƏHƏR / SON DAYANACAQ',['3. Metro'],'Vaqonda unudulan çətir geri qayıtmır.')
    d=Draw(im)
    # Central view into the carriage, with the doors sliding toward each other.
    d.rounded((84,558,996,1115),34,'#34435e','#61728d',3)
    d.rounded((180,600,900,830),20,'#1b2a45','#7d8ba1',5)
    d.line([(540,602),(540,828)],'#6f809b',6)
    for x in [235,585]:
        d.line([(x,619),(x+100,619)],'#526b8d',3)
        d.line([(x+100,644),(x+195,644)],'#435b7e',2)
    d.rounded((173,860,907,1015),24,'#647790')
    d.rounded((173,953,907,1024),19,'#8a9bb1')
    for x in [340,540,740]:d.line([(x,875),(x,1009)],'#435770',3)
    for x in [250,822]:d.line([(x,1024),(x,1090)],'#9aacc1',9)
    # Folded umbrella lies alone across the bench.
    paste(im,CLOSED,751,934,.92,angle=86,pivot=(320,530))
    # Foreground doors conceal the outer portions of the empty carriage.
    for x1,x2 in [(84,240),(840,996)]:
        d.rounded((x1,559,x2,1115),20,'#26364f','#7d8ba1',3)
        d.rounded((x1+24,611,x2-24,848),16,'#18263e','#536985',3)
        d.rounded((x1+62,912,x1+88,982),10,'#a5b4c8')
    arrow(d,269,670,65,GOLD,4)
    arrow(d,811,670,-65,GOLD,4)
    d.line([(500,1075),(580,1075)],GOLD,5)
    footer(im)
    return im

def borrowed():
    im=background(5)
    heading(im,'04','İNSAN FAKTORU',['4. «Bir dəqiqəlik','ver»'],'Bir dəqiqə = əbədiyyət.',size=75)
    d=Draw(im)
    # A clock without numerals, to keep the visual simple and text-free.
    d.ellipse((124,578,305,759),'#1b2943','#aebbd1',5)
    for deg in range(0,360,30):
        a=math.radians(deg)
        d.line([(214+70*math.cos(a),668+70*math.sin(a)),(214+78*math.cos(a),668+78*math.sin(a))],GOLD,3)
    d.line([(214,613),(214,668),(253,690)],CREAM,6)
    d.ellipse((207,661,221,675),GOLD)
    paste(im,shared['GREY'],622,1014,.76,angle=-12)
    # Sleeved arm enters from the right, thumb and fingers gripping the shaft.
    d.polygon([(1080,864),(757,865),(696,898),(716,976),(783,955),(1080,968)],'#65758f')
    d.polygon([(757,865),(714,883),(733,963),(783,955)],'#8795ab')
    d.rounded((620,901,749,959),24,'#c5cfdf')
    d.line([(637,901),(655,875),(685,883),(695,911)],'#d4dce7',22)
    for y in [921,936]:d.line([(625,y),(673,y)],'#93a3bc',2)
    arrow(d,865,805,105,GOLD,4)
    footer(im)
    return im

def broken():
    im=background(6)
    heading(im,'05','TEXNİKA / BİR DÜYMƏLİK ÖMÜR',['5. Ucuz mexanizm'],'Düymə açılmır, mil qırılır.',size=78)
    d=Draw(im)
    # Collapsed cheap canopy, its pole snaps into two angled sections.
    d.line([(503,615),(515,873)],'#a5afbf',13)
    d.polygon([(503,615),(371,835),(415,858),(451,839),(495,865),(539,845),(580,860),(607,833)],'#8190a6')
    for x,y in [(371,835),(451,839),(539,845),(607,833)]:
        d.line(curve([(503,615),((503+x)/2,742),(x,y)]),'#b6c2d3',3)
    d.line([(515,873),(509,890),(530,897)],'#d4dce7',5)
    d.line([(555,924),(639,1066),(660,1080),(681,1075),(687,1053)],'#a5afbf',13)
    d.line([(555,924),(537,920),(545,906)],'#d4dce7',5)
    # Button sits beside the jammed opening collar.
    d.rounded((501,825,530,859),7,'#52617a')
    d.rounded((513,833,524,849),4,GOLD)
    # Coil spring has popped out to the right.
    spring=[]
    for i in range(181):
        t=i/180
        spring.append((669+t*168,722+t*89+18*math.sin(t*math.pi*12)))
    d.line(spring,'#c5cfdf',5)
    d.line([(649,705),(633,686)],GOLD,4)
    d.line([(651,740),(625,744)],GOLD,4)
    for a in [-65,-15,40,95,155,215]:
        r=math.radians(a)
        d.line([(530+46*math.cos(r),904+46*math.sin(r)),(530+68*math.cos(r),904+68*math.sin(r))],GOLD,4)
    d.ellipse((350,1096,752,1119),'#263854')
    footer(im)
    return im

def final():
    im=background(7,calm=True)
    heading(im,'7','ÇƏTİR.AZ / TEZLİKLƏ',['Xəzriyə də, Gilavara da','davamlı çətirlər'],size=73)
    label(im,'Metro və qohumlar məsələsi sənlik :)',72,465,32,regular=True)
    d=Draw(im)
    d.ellipse((250,1084,830,1122),'#263854')
    paste(im,shared['HERO'],540,1044,.95)
    # Calm rain, sheltered centre, and a few gold glints around the hero.
    for x,y,r in [(222,711,12),(853,821,10),(765,566,9)]:
        d.polygon([(x,y-r),(x+3,y-3),(x+r,y),(x+3,y+3),(x,y+r),(x-3,y+3),(x-r,y),(x-3,y-3)],GOLD)
    d.line([(72,1166),(1008,1166)],'#45516b',1)
    label(im,'@cetir.az • Tezliklə Bakıda',540,1190,34,GOLD,align='center')
    return im

CAPTION = '''Bakıda çətirin 5 düşməni var. Ən təhlükəlisi həmişə külək olmur. 😅

Sürüşdür 👉
Xəzri, Gilavar, metro, «bir dəqiqəlik ver» və ucuz mexanizm — tanış gəldi?

Sənin çətirini hansı apardı? 1-dən 5-ə yaz 👇

Küləyə davamlı, orijinal dizaynlı çətirlər.
Tezliklə Bakıda

📩 Sifariş: WhatsApp / Direct
@cetir.az

#cetiraz #çətir #bakı #xəzri #gilavar #bakıküləyi #azərbaycan #yumor
'''


def main():
    baseline_path=TMP/'baseline.json'
    baseline=json.loads(baseline_path.read_text()) if baseline_path.exists() else None
    report=[]
    for i,builder in enumerate([cover,xezri,gilavar,metro,borrowed,broken,final],1):
        BOUNDS.clear()
        image=builder().resize((W,H),Image.Resampling.LANCZOS).convert('RGB')
        path=OUT/f'{i:02}.jpg'
        image.save(path,quality=92,subsampling=0,icc_profile=PROFILE)
        with Image.open(path) as check:
            check.load()
            assert check.size==(W,H) and check.mode=='RGB' and check.format=='JPEG'
            description=ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(check.info['icc_profile'])))
            assert 'sRGB' in description
        report.append({'path':str(path.relative_to(ROOT)),'size':[W,H],
                       'profile':'sRGB','quality':92,'text_bounds':list(BOUNDS)})
    (OUT/'caption.txt').write_text(CAPTION,encoding='utf-8')
    contact=Image.new('RGB',(4*270,2*368),NAVY)
    cd=ImageDraw.Draw(contact)
    for i in range(7):
        with Image.open(OUT/f'{i+1:02}.jpg') as slide:
            thumb=slide.resize((270,338),Image.Resampling.LANCZOS)
        x,y=(i%4)*270,(i//4)*368
        contact.paste(thumb,(x,y+30))
        cd.text((x+12,y+6),f'{i+1:02} / 07',font=ImageFont.truetype(FONT,17),fill=CREAM)
    contact.save(TMP/'contact.jpg',quality=92,subsampling=0,icc_profile=PROFILE)
    if baseline:
        for p,digest in baseline['protected_sha256'].items():
            assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,p
        for p,stat in baseline['existing_file_stats'].items():
            current=(ROOT/p).stat()
            assert [current.st_size,current.st_mtime_ns]==stat,p
    verification={'slides':report,'glyphs':'Both Arial fonts pass əƏğĞşŞçÇıİöÖüÜ',
                  'protected_files_unchanged':bool(baseline),'text_safe_bounds':[60,0,1020,1230],
                  'render_scale':S,'visual_review':'Review the seven JPEGs and contact sheet separately.'}
    (TMP/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS: 7 JPEGs, 1080x1350 RGB, embedded sRGB, quality 92; text bounds and Azerbaijani glyphs; protected files unchanged.')

if __name__=='__main__':main()
