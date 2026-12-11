#!/usr/bin/env python3
"""Deterministic 450-frame vector animation; Pillow + NumPy, no downloads.
Brand paths/transforms are read verbatim from posts/01-tezlikle/design.html.
Run ./build.sh. All generated files are confined to this directory.
"""
import array
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import wave
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
TMP.mkdir(exist_ok=True)
W, H, FPS, DURATION = 1080, 1920, 30, 15
FF, PROBE = os.environ.get('FFMPEG', 'ffmpeg'), os.environ.get('FFPROBE', 'ffprobe')
CREAM, GOLD, NAVY = '#f5efe3', '#e8b94a', '#141b30'
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
REG = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
SOURCE = ROOT / 'posts/01-tezlikle/design.html'
RAIN = ROOT / 'posts/04-reels-gozunu-yum/rain.mp3'
CHECKS = [1.0, 3.5, 4.8, 8.0, 10.0, 13.0]

def run(args, capture=False):
    return subprocess.run(args, check=True, capture_output=capture, text=capture)

def ff(args):
    return run([FF, '-hide_banner', '-loglevel', 'error', '-y', *args])

# Baseline dependency and glyph checks before any rendering.
f = ImageFont.truetype(FONT, 80)
missing = bytes(f.getmask('\uffff'))
assert all(bytes(f.getmask(c)) != missing for c in 'əƏğĞşŞçÇıİöÖüÜ'), 'Missing Azerbaijani glyph'
assert SOURCE.is_file() and RAIN.is_file()
(TMP / 'baseline.json').write_text(json.dumps({
    'task': 'new animation: no pre-existing output or test suite',
    'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    'rain_sha256': hashlib.sha256(RAIN.read_bytes()).hexdigest(),
    'font_glyphs': 'əƏğĞşŞçÇıİöÖüÜ: all present',
    'ffmpeg': run([FF, '-version'], True).stdout.splitlines()[0],
    'required_output': [W, H, FPS, 'h264', 'aac', '14–16 seconds', 'peak below -1 dBFS'],
}, ensure_ascii=False, indent=2))

# A small SVG path sampler retains the exact original cubic/quadratic paths.
# The brand has one SVG A command: its 300 px radius semicircular canopy.
def path_points(path):
    tokens = re.findall(r'[MLCQAZ]|[-+]?(?:\d*\.\d+|\d+)', path)
    pts, i, current = [], 0, (0, 0)
    while i < len(tokens):
        op = tokens[i]; i += 1
        count = {'M':2, 'L':2, 'C':6, 'Q':4, 'A':7, 'Z':0}[op]
        p = list(map(float, tokens[i:i+count])); i += count
        if op in ('M', 'L'):
            current = tuple(p); pts.append(current)
        elif op in ('C', 'Q'):
            start = np.array(current)
            end = np.array(p[-2:])
            for u in np.linspace(0, 1, 30)[1:]:
                if op == 'C':
                    point = (1-u)**3*start + 3*(1-u)**2*u*np.array(p[:2]) + 3*(1-u)*u*u*np.array(p[2:4]) + u**3*end
                else:
                    point = (1-u)**2*start + 2*(1-u)*u*np.array(p[:2]) + u*u*end
                pts.append(tuple(point))
            current = tuple(end)
        elif op == 'A':
            assert p == [300, 300, 0, 0, 1, 840, 470]
            pts.extend((540+300*math.cos(a), 470+300*math.sin(a)) for a in np.linspace(math.pi, 2*math.pi, 160)[1:])
            current = (840, 470)
    return pts

def matrix(spec):
    m = np.eye(3)
    for op, values in re.findall(r'(translate|scale|rotate)\(([^)]+)\)', spec):
        v = list(map(float, re.findall(r'[-+]?(?:\d*\.\d+|\d+)', values)))
        a = np.eye(3)
        if op == 'translate': a[0,2], a[1,2] = v[0], v[1] if len(v)>1 else 0
        if op == 'scale': a[0,0], a[1,1] = v[0], v[1] if len(v)>1 else v[0]
        if op == 'rotate':
            r = math.radians(v[0]); a[:2,:2] = [[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]]
        m = m @ a
    return m

svg = ET.fromstring(SOURCE.read_text().split('<svg',1)[1].split('</svg>')[0].join(['<svg','</svg>']))
ns = {'s':'http://www.w3.org/2000/svg'}
paths = {p.attrib.get('id'):p.attrib['d'] for p in svg.findall('.//s:path', ns) if 'id' in p.attrib}
assert 'buta' in paths and 'canopy' in paths
S = 2
OFFSET = np.array([220, 120])
def coords(points, transform=None):
    p = np.array(points)
    if transform is not None: p = (transform @ np.column_stack([p, np.ones(len(p))]).T).T[:,:2]
    return [tuple(x) for x in ((p - OFFSET)*S)]

def source_umbrella(hero=True):
    im = Image.new('RGBA', (640*S, 640*S))
    d = ImageDraw.Draw(im)
    # Same shaft, gold J handle, and top finial as the original artwork.
    shaft = svg.findall('s:path', ns)[0].attrib['d']
    shaft_points=coords(path_points(shaft))
    shaft_color=GOLD if hero else '#a5afbf'
    d.line(shaft_points, fill=shaft_color, width=12*S, joint='curve')
    # Union round disks along the sampled curve prevents Pillow's tiny stroke
    # seams and preserves the source SVG's round stroke caps.
    for x,y in shaft_points:
        r=6*S
        d.ellipse((x-r,y-r,x+r,y+r),fill=shaft_color)
    tips=coords([(540,170),(540,140)])
    d.line(tips, fill=shaft_color, width=10*S)
    for x,y in tips:d.ellipse((x-5*S,y-5*S,x+5*S,y+5*S),fill=shaft_color)
    mask = Image.new('L', im.size)
    ImageDraw.Draw(mask).polygon(coords(path_points(paths['canopy'])), fill=255)
    gradient = Image.new('RGBA', im.size)
    gd = ImageDraw.Draw(gradient)
    top, bottom = ((200,40,58),(142,20,36)) if hero else ((167,179,195),(100,115,137))
    for y in range(im.height):
        u = max(0,min(1,(y/S+120-170)/300))
        gd.line((0,y,im.width,y), fill=tuple(round(a*(1-u)+b*u) for a,b in zip(top,bottom)))
    im.paste(gradient, (0,0), mask)
    d = ImageDraw.Draw(im)
    if hero:
        for use in svg.findall('.//s:g[@fill="#e8b84a"]/s:use', ns):
            d.polygon(coords(path_points(paths['buta']), matrix(use.attrib['transform'])), fill='#e8b84a')
        for c in svg.findall('.//s:g[@fill="#8e1424"]/s:circle', ns):
            x,y,r = [float(c.attrib[k]) for k in ('cx','cy','r')]
            d.ellipse(((x-r-220)*S,(y-r-120)*S,(x+r-220)*S,(y+r-120)*S),fill='#8e1424')
    for rib in svg.findall('.//s:g[@stroke="#6e0f1b"]/s:path', ns):
        d.line(coords(path_points(rib.attrib['d'])), fill='#891a2a' if hero else '#7d8ba1', width=3*S, joint='curve')
    return im.resize((640,640),Image.Resampling.LANCZOS)

HERO, GREY = source_umbrella(True), source_umbrella(False)
HERO.save(TMP/'brand_umbrella.png')
# Exposed ribs form a bowl, with a clearly concave upper edge and raised tips.
def inverted():
    im = Image.new('RGBA',(640*S,640*S)); d=ImageDraw.Draw(im)
    def p(q): return [(x*S,y*S) for x,y in q]
    d.line(p([(320,310),(320,570),(335,592),(360,590),(380,565)]),fill='#a5afbf',width=12*S,joint='curve')
    rim = [(20+600*u,160+115*math.sin(math.pi*u)) for u in np.linspace(0,1,130)]
    bowl = [(620-600*u,160+260*math.sin(math.pi*u)) for u in np.linspace(0,1,130)]
    d.polygon(p(rim+bowl),fill='#71829a')
    d.line(p(rim),fill='#d3dae4',width=5*S)
    for xx in [20,95,170,245,395,470,545,620]:
        tip=(xx,160+115*math.sin(math.pi*(xx-20)/600))
        curve=[((1-u)**2*tip[0]+2*(1-u)*u*320+u*u*320,(1-u)**2*tip[1]+2*(1-u)*u*445+u*u*420) for u in np.linspace(0,1,40)]
        d.line(p(curve), fill='#d2dbe8',width=4*S,joint='curve')
    d.line(p(bowl),fill='#a5afbf',width=4*S)
    return im.resize((640,640),Image.Resampling.LANCZOS)
INVERTED=inverted()

def clamp(x): return max(0., min(1., x))
def ease(x): x=clamp(x); return x*x*(3-2*x)
def enter(t,start,d=.3):
    u=clamp((t-start)/d)
    return 1+2.2*(u-1)**3+1.2*(u-1)**2

def envelope(t,start,end,ramp=.3): return ease((t-start)/ramp)*ease((end-t)/ramp)

def paste_asset(im,asset,x,y,scale=1,angle=0,sx=1,sy=1,alpha=1):
    if alpha<=0 or scale<=0: return
    # Pivot is the person's grip: source (540,650), crop offset (220,120).
    a=asset.resize((max(1,round(640*scale*sx)),max(1,round(640*scale*sy))),Image.Resampling.BICUBIC)
    pivot=(320*scale*sx,530*scale*sy)
    if alpha<1: a.putalpha(a.getchannel('A').point(lambda v:round(v*alpha)))
    if angle:
        old=a.size; a=a.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        r=math.radians(angle); dx=pivot[0]-old[0]/2; dy=pivot[1]-old[1]/2
        pivot=(a.width/2+math.cos(r)*dx+math.sin(r)*dy,a.height/2-math.sin(r)*dx+math.cos(r)*dy)
    im.alpha_composite(a,(round(x-pivot[0]),round(y-pivot[1])))

FONTS={}
def font(size,regular=False):
    key=(size,regular)
    if key not in FONTS: FONTS[key]=ImageFont.truetype(REG if regular else FONT,size)
    return FONTS[key]
TEXT_CACHE={}
def text(im,msg,y,size=70,color=CREAM,progress=1,alpha=1,regular=False,cx=510):
    if progress<=0 or alpha<=0:return
    key=(msg,size,color,regular)
    if key not in TEXT_CACHE:
        f=font(size,regular); b=f.getbbox(msg); width=b[2]-b[0]
        assert width<=870,(msg,width)
        tile=Image.new('RGBA',(width+20,b[3]-b[1]+28)); d=ImageDraw.Draw(tile)
        d.text((10-b[0],12-b[1]),msg,font=f,fill='#0c1325',stroke_width=2,stroke_fill='#0c1325')
        d.text((10-b[0],8-b[1]),msg,font=f,fill=color)
        TEXT_CACHE[key]=tile
    tile=TEXT_CACHE[key].copy(); s=.88+.12*progress
    tile=tile.resize((round(tile.width*s),round(tile.height*s)),Image.Resampling.LANCZOS)
    a=clamp(alpha*min(1,progress*2));tile.putalpha(tile.getchannel('A').point(lambda v:round(v*a)))
    x=round(cx-tile.width/2)
    assert x>=65 and x+tile.width<=960,(msg,x,tile.width)
    assert y+tile.height<1600,(msg,y,tile.height)
    im.alpha_composite(tile,(x,round(y-14*(1-progress))))

# Quiet navy gradient and drawn Baku roofline, all behind the scene.
base=Image.new('RGBA',(W,H));bd=ImageDraw.Draw(base)
for y in range(H):
    q=y/H; a=(31,42,74);b=(20,27,48)
    bd.line((0,y,W,y),fill=tuple(round(x*(1-q)+z*q) for x,z in zip(a,b)))
bd.line((0,1550,W,1550),fill='#394663',width=2)
for x,w,h in [(0,130,150),(100,160,220),(235,100,110),(790,140,190),(915,170,260)]:
    bd.rectangle((x,1550-h,x+w,1550),fill='#1b2641')
    for yy in range(1550-h+25,1520,38):
        for xx in range(x+18,x+w-12,32):bd.rectangle((xx,yy,xx+7,yy+13),fill='#27344f')
rng=random.Random(112)
drops=[(rng.uniform(-150,W),rng.uniform(-50,H),rng.uniform(26,58),rng.uniform(530,850)) for _ in range(76)]
windlines=[(rng.uniform(-W,W),rng.uniform(660,1480),rng.uniform(100,260),rng.uniform(0,1)) for _ in range(22)]

def score(im,t,hero=False):
    st=9.05 if hero else 4.12
    p=enter(t,st,.34)
    if p<=0:return
    bump=1+.045*math.exp(-7*max(0,t-st))*math.sin(22*max(0,t-st))
    box=Image.new('RGBA',(860,150));d=ImageDraw.Draw(box)
    d.rounded_rectangle((0,0,859,149),radius=29,fill=(12,20,37,235),outline='#52607a',width=2)
    box=box.resize((round(860*bump),round(150*bump)),Image.Resampling.BICUBIC)
    box.putalpha(box.getchannel('A').point(lambda v:round(v*min(1,p))))
    im.alpha_composite(box,(round(510-box.width/2),round(455-(box.height-150)/2)))
    text(im,'Xəzri',497,48,progress=p,cx=232)
    text(im,'1 : 1' if hero else '1 : 0',486,67,GOLD if hero else CREAM,progress=p,cx=497)
    text(im,'çətir.az' if hero else 'Adi çətir',500,43,GOLD if hero else '#a8b3c6',progress=p,cx=747)

def person(im,t,alpha=1,shake=0):
    if alpha<=0:return
    layer=Image.new('RGBA',(W,H));d=ImageDraw.Draw(layer)
    shrug=math.sin((t-5.5)*math.pi*2)*10*envelope(t,5.5,6.5,.15)
    x=460+shake
    d.ellipse((x-143,1524,x+182,1567),fill=(80,104,143,70))
    d.line((x-30,1350,x-49,1505),fill='#8795ab',width=38)
    d.line((x+30,1350,x+63,1505),fill='#8795ab',width=38)
    d.rounded_rectangle((x-87,1490,x-20,1528),radius=15,fill='#bdc7d7')
    d.rounded_rectangle((x+43,1490,x+111,1528),radius=15,fill='#bdc7d7')
    d.rounded_rectangle((x-65,1100,x+65,1376),radius=45,fill='#65758f')
    d.polygon([(x-60,1210),(x+60,1210),(x+80,1382),(x-80,1382)],fill='#65758f')
    d.line((x-42,1142,x-102,1247-shrug,x-128,1224-shrug),fill='#8795ab',width=30,joint='curve')
    d.ellipse((x-145,1207-shrug,x-113,1239-shrug),fill='#c5cfdf')
    # Right arm bent upward, ending at shaft grip (570,1150).
    d.line((x+45,1142,x+88,1222-shrug,570+shake,1150),fill='#8795ab',width=30,joint='curve')
    d.ellipse((553+shake,1134,587+shake,1168),fill='#d4dce7')
    d.rounded_rectangle((x-16,1070,x+16,1129),radius=12,fill='#aebcd0')
    d.ellipse((x-49,991,x+49,1093),fill='#c5cfdf')
    d.pieslice((x-51,988,x+51,1087),180,350,fill='#43526e')
    if alpha<1:layer.putalpha(layer.getchannel('A').point(lambda v:round(v*alpha)))
    im.alpha_composite(layer)

def render(t):
    im=base.copy();d=ImageDraw.Draw(im)
    gust1=envelope(t,2.15,5.6,.65);gust2=envelope(t,7.85,11.5,.7)
    wind=gust1+1.35*gust2
    for x,y,length,speed in drops:
        yy=(y+t*speed)%(H+100)-50
        xx=(x+t*(55+wind*230))%(W+200)-100
        dx=9+wind*length*1.5
        # Rain never passes through the shelter of the open canopy.
        protected=(t<4.0 or (7.35<t<14.8)) and 990<yy<1480 and 300<xx<810
        if not protected:d.line((xx,yy,xx+dx,yy+length),fill='#405477',width=2)
    for j,(x,y,length,phase) in enumerate(windlines):
        if wind>.03:
            xx=((x+t*(930+wind*430))%(W+length+200))-length-100
            a=int(70*min(1,wind)); col=(65+a//3,88+a//3,123+a//3)
            d.arc((xx,y-18,xx+length,y+18),190,340,fill=col,width=2 if j%3 else 3)
    # Newspaper cartwheels through the first gust.
    if 2.6<t<4.2:
        u=ease((t-2.6)/1.6);paper=Image.new('RGBA',(100,76));pd=ImageDraw.Draw(paper)
        pd.polygon([(6,7),(87,0),(97,65),(0,75)],fill='#a9b2c2')
        for yy in [18,30,42,54]:pd.line((15,yy,79,yy-5),fill='#687892',width=3)
        paper=paper.rotate(-u*550,Image.Resampling.BICUBIC,expand=True)
        im.alpha_composite(paper,(round(-170+u*1410),round(1190-210*math.sin(u*math.pi))))
    shake=(2.5*math.sin(37*t)+1.6*math.sin(19*t))*gust2
    ending=ease((t-11.5)/.65)
    person(im,t,alpha=1-ending,shake=shake)
    if t<4.04:
        shake_angle=gust1*(3*math.sin(t*31)+2*math.sin(t*19))*(1+ease((t-3.2)/.8))
        paste_asset(im,GREY,570,1150,angle=shake_angle,sx=1-.06*gust1,sy=1-.025*gust1)
    elif t<5.5:
        flip=enter(t,4.04,.23)
        fly=ease((t-4.95)/.55)
        paste_asset(im,INVERTED,570+fly*1050,1150-fly*430,angle=fly*-330+3*math.sin(t*19)*(1-fly),sy=.82+.18*flip)
        if t<4.33:
            r=clamp((t-4.04)/.29)*100
            dd=ImageDraw.Draw(im)
            for k in range(7):
                a=k*math.tau/7; xx=570+math.cos(a)*r;yy=855+math.sin(a)*r
                dd.line((xx,yy,xx+math.cos(a)*25,yy+math.sin(a)*25),fill=CREAM,width=4)
    if 5.0<t<7.25:
        dd=ImageDraw.Draw(im)
        for k in range(5):
            u=((t-5)*2+k*.21)%1
            xx=418+k*23+math.sin(k*2)*u*30;yy=991-90*math.sin(u*math.pi)
            dd.ellipse((xx-4,yy-7,xx+4,yy+7),fill='#7c99c0')
    if t>=6.5:
        u=(t-6.5)/.65
        drop=1-enter(t,6.5,.65)
        opening=ease((t-7.02)/.43)
        flex=gust2*(.035*math.sin(14*(t-7.85))*math.exp(-.4*max(0,t-8.1))+.025*math.sin(6*t))
        paste_asset(im,HERO,570+shake-60*ending,1150-1450*drop+100*ending,
                    scale=1-.05*ending,angle=-2.6*gust2+math.sin(t*12)*gust2,
                    sx=.07+.93*opening,sy=1-flex)
        if 7.23<t<7.92:
            a=envelope(t,7.23,7.92,.14);dd=ImageDraw.Draw(im)
            for xx,yy,sz in [(310,733,20),(785,810,15),(654,661,14)]:
                sz*=a;dd.polygon([(xx,yy-sz),(xx+sz*.25,yy-sz*.25),(xx+sz,yy),(xx+sz*.25,yy+sz*.25),(xx,yy+sz),(xx-sz*.25,yy+sz*.25),(xx-sz,yy),(xx-sz*.25,yy-sz*.25)],fill=GOLD)
        if wind>.1 and opening>.95:
            dd=ImageDraw.Draw(im)
            for k in range(7):
                u=((t-7.3)*2.3+k*.15)%1
                side=-1 if k%2 else 1;xx=570+side*(297+u*65);yy=970+u*u*180
                dd.line((xx,yy,xx+side*7,yy+17),fill='#819bc1',width=3)
    # All essential typography stays inside x=65..960, y<1600.
    if t<2.05:
        text(im,'BAKI HAVA PROQNOZU',196,29,GOLD,progress=enter(t,.1))
        text(im,'Bakıda adi çətir',292,76,progress=enter(t,.18))
        text(im,'almısan?',391,89,progress=enter(t,.30))
    elif t<5.5:
        text(im,'Xəzri gəlir...',277,85,progress=enter(t,2.05))
        text(im,'Planlar dəyişdi.',386,32,'#aebbd1',progress=enter(t,3.1),alpha=ease((t-3.1)/.2))
        if t>=4.12:score(im,t)
    elif t<6.5:
        text(im,'Tanışdır?',288,79,progress=enter(t,5.5))
        score(im,t)
    elif t<11.5:
        text(im,'Bu dəfə yox.',277,88,progress=enter(t,6.65))
        if t<9.05:score(im,t)
        else:score(im,t,True)
    else:
        p=enter(t,11.5,.4)
        text(im,'Küləyə davamlı',270,77,progress=p)
        text(im,'çətirlər',367,91,progress=p)
        text(im,'buta • xalça • nar naxışları',501,40,progress=enter(t,11.75),regular=True)
        text(im,'@cetir.az • Tezliklə Bakıda',588,41,GOLD,progress=enter(t,12.0))
        text(im,'Xəzri neçə çətirini aparıb?',1395,38,progress=enter(t,12.3))
        text(im,'Şərhdə yaz',1456,37,GOLD,progress=enter(t,12.5))
    if gust2>.01:
        dx=round(2*gust2*math.sin(33*t));dy=round(2*gust2*math.sin(27*t))
        im=im.transform(im.size,Image.Transform.AFFINE,(1,0,-dx,0,1,-dy),fillcolor=NAVY)
    if t>14.55:
        shade=Image.new('RGBA',(W,H),(20,27,48,round(255*ease((t-14.55)/.45))))
        im.alpha_composite(shade)
    return im.convert('RGB')

print('Rendering 450 procedural frames into H.264...',flush=True)
cmd=[FF,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
     '-an','-c:v','libx264','-preset','medium','-crf','18','-threads','4','-pix_fmt','yuv420p',str(TMP/'picture.mp4')]
proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
try:
    for n in range(FPS*DURATION):
        proc.stdin.write(render(n/FPS).tobytes())
        if n%90==0:print(f'  frame {n}/450',flush=True)
    proc.stdin.close()
    assert proc.wait()==0,'Video encoder failed'
except BaseException:
    proc.kill();proc.wait();raise

# Deterministic sound design: filtered stereo noise, snap, whoosh, bell and boings.
print('Synthesizing gentle wind, snap, sparkle and score bumps...',flush=True)
SR=48000;N=SR*DURATION;times=np.arange(N)/SR
rand=np.random.default_rng(20261119)
noise=rand.normal(size=N)
freq=np.fft.rfftfreq(N,1/SR)
weight=(np.maximum(freq,70)/300)**-.65
weight*=1-np.exp(-(freq/105)**2)
weight*=np.exp(-(freq/2600)**2)
wind=np.fft.irfft(np.fft.rfft(noise)*weight,n=N);wind/=np.std(wind)
def ev(start,end,ramp):
    a=np.clip((times-start)/ramp,0,1);b=np.clip((end-times)/ramp,0,1)
    return a*a*(3-2*a)*b*b*(3-2*b)
env=.032*ev(2.05,5.6,.7)+.047*ev(7.8,11.55,.8)
mono=wind*env*(.83+.17*np.sin(times*8))
# The paper/umbrella fly-away gets a soft moving broadband whoosh.
mono+=noise*.018*np.exp(-((times-5.16)/.16)**2)
def add(start,dur,kind,amp):
    idx=round(start*SR);n=round(dur*SR);t=np.arange(n)/SR
    attack=np.minimum(1,t/.004)
    if kind=='snap':v=(rand.normal(size=n)*.65+np.sin(math.tau*180*t)) * np.exp(-t*65)
    elif kind=='ding':v=(np.sin(math.tau*1568*t)+.45*np.sin(math.tau*2352*t)+.2*np.sin(math.tau*3136*t))*np.exp(-t*6)
    else:v=np.sin(math.tau*(165*t-110*t*t))*np.exp(-t*12)
    mono[idx:idx+n]+=amp*v*attack*np.minimum(1,(dur-t)/.025)
add(4.04,.15,'snap',.16)
add(4.12,.36,'boing',.09)
add(7.27,.85,'ding',.115)
add(9.05,.38,'boing',.1)
mono*=np.minimum(1,times/.25)*np.minimum(1,(DURATION-times)/.6)
stereo=np.column_stack((mono,mono*.9+np.roll(wind,370)*env*.16))
assert np.max(np.abs(stereo))<1
with wave.open(str(TMP/'effects.wav'),'wb') as wav:
    wav.setnchannels(2);wav.setsampwidth(2);wav.setframerate(SR)
    wav.writeframes((stereo*32767).astype('<i2').tobytes())
audio=(f'[1:a]atrim=0:{DURATION},asetpts=PTS-STARTPTS,loudnorm=I=-31:TP=-9:LRA=7,'
       'volume=0.7,afade=t=in:d=0.35,afade=t=out:st=14.3:d=0.7[r];'
       '[r][2:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.79:level=false:latency=true[a]')
ff(['-i',str(TMP/'picture.mp4'),'-stream_loop','-1','-i',str(RAIN),'-i',str(TMP/'effects.wav'),
    '-filter_complex',audio,'-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-ar',str(SR),
    '-t',str(DURATION),'-movflags','+faststart','-metadata','title=Xəzri vs çətir | çətir.az',str(OUT/'xezri.mp4')])

# Dedicated cover: the loss on the left, the upcoming hero on the right.
cover=base.copy()
text(cover,'BAKI DERBİSİ',240,34,GOLD)
text(cover,'Xəzri 1 : 0',343,99)
text(cover,'Adi çətir',468,65,'#a8b3c6')
cd=ImageDraw.Draw(cover)
cd.line((510,760,510,1330),fill='#465471',width=2)
paste_asset(cover,INVERTED,283,1290,scale=.61,angle=-12)
paste_asset(cover,HERO,749,1290,scale=.65,angle=6)
text(cover,'REVANŞ BAŞLAYIR.',1395,47,GOLD)
text(cover,'@cetir.az • Tezliklə',1490,37)
cover.convert('RGB').save(OUT/'cover.jpg',quality=96,subsampling=0)
(OUT/'caption.txt').write_text(
    'Bakıda hava proqnozu: Xəzri. Adi çətirin planı: uçmaq. 😅\n\n'
    'Bu dəfə revanşa hazırıq. ☂️\n'
    'Küləyə davamlı, buta, xalça və nar naxışlı çətirlər — tezliklə Bakıda!\n\n'
    'Xəzri neçə çətirini aparıb? Şərhdə yaz 👇\n\n'
    '@cetir.az\n'
    '#cetiraz #çətir #xəzri #bakı #bakıküləyi #azərbaycan #reels #tezliklə\n',
    encoding='utf-8')

for t in CHECKS:
    ff(['-ss',str(t),'-i',str(OUT/'xezri.mp4'),'-frames:v','1','-update','1',str(TMP/f'check_{t:.1f}.png')])
contact=Image.new('RGB',(360*len(CHECKS),686),NAVY)
for i,t in enumerate(CHECKS):
    frame=Image.open(TMP/f'check_{t:.1f}.png').resize((360,640),Image.Resampling.LANCZOS)
    contact.paste(frame,(i*360,46))
    ImageDraw.Draw(contact).text((i*360+20,10),f'{t:.1f} s',font=font(24),fill=CREAM)
contact.save(TMP/'contact.jpg',quality=94,subsampling=0)

probe=json.loads(run([PROBE,'-v','error','-show_streams','-show_format','-of','json',str(OUT/'xezri.mp4')],True).stdout)
v=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['r_frame_rate'])==(1080,1920,'h264','yuv420p','30/1')
assert a['codec_name']=='aac' and 14<=float(probe['format']['duration'])<=16
volume=run([FF,'-hide_banner','-i',str(OUT/'xezri.mp4'),'-af','volumedetect','-vn','-f','null','-'],True).stderr
peak=float(re.search(r'max_volume: ([-\d.]+) dB',volume).group(1));assert peak < -1,peak
(TMP/'volume.txt').write_text(volume)
(TMP/'probe.json').write_text(json.dumps(probe,indent=2))
# A faststart file has its moov atom before its mdat atom.
raw=(OUT/'xezri.mp4').read_bytes();assert raw.find(b'moov')<raw.find(b'mdat')
report={'duration_s':float(probe['format']['duration']),'max_volume_db':peak,
        'frames_checked':CHECKS,'render_method':'Pillow + NumPy procedural vector animation, exact source SVG paths, 450 frames piped to ffmpeg',
        'notes':'Azerbaijani glyph assertions; safe typography bounds; exposed inverted ribs at 4.8s; seeded synthesized stereo effects plus existing rain. Visual QA required on extracted frames.',
        'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'frames':450,'faststart':True}
(TMP/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
