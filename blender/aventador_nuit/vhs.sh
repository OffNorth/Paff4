#!/usr/bin/env bash
# Effet VHS en post-production : vhs.sh <motif_images> <sortie.mp4> [nb_images]
# ex. : vhs.sh "frames/f_%04d.png" aventador_vhs.mp4
set -euo pipefail
IN="$1"; OUT="$2"; N="${3:-}"
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf
LIMIT=(); [ -n "$N" ] && LIMIT=(-frames:v "$N")
TXT="fontfile=$FONT:fontcolor=white@0.92:shadowcolor=black@0.7:shadowx=3:shadowy=3"
ffmpeg -y -hide_banner -loglevel error -framerate 24 -i "$IN" \
  -f lavfi -i "color=c=white:s=1280x720:r=24,geq=lum='if(lt(mod(Y\,3)\,1)\,170\,255)':cb=128:cr=128,format=yuv420p" \
  -filter_complex "
  [0:v]format=yuv420p,
    scale=480:270:flags=bilinear,scale=1280:720:flags=bicubic,
    gblur=sigma=4:sigmaV=0.4:planes=6,
    chromashift=cbh=-5:crh=6,
    rgbashift=rh=-3:bh=3,
    curves=all='0/0.07 0.5/0.52 1/0.9',
    eq=saturation=1.3:contrast=0.95:gamma_r=1.04:gamma_b=0.96,
    noise=alls=16:allf=t,
    tmix=frames=2:weights='1 0.35'[v];
  [v][1:v]blend=c0_mode=multiply:c1_mode=normal:c2_mode=normal:shortest=1,
    vignette=angle=PI/4.5,
    rgbashift=rh=-18:gh=10:bh=24:enable='lt(mod(t\,3.7)\,0.12)',
    drawbox=x=0:y='ih-46-mod(t*220\,ih/3)':w=iw:h=14:color=white@0.18:t=fill:enable='lt(mod(t\,2.9)\,0.25)',
    drawtext=$TXT:fontsize=46:text='PLAY ▶':x=60:y=50,
    drawtext=$TXT:fontsize=40:text='SP':x=w-140:y=50,
    drawtext=$TXT:fontsize=40:text='DEC. 20 1998':x=60:y=h-110,
    drawtext=$TXT:fontsize=40:text='PM 11\:47\:%{eif\:mod(trunc(t)+12\,60)\:d\:2}':x=w-420:y=h-110
  [o]" -map "[o]" "${LIMIT[@]}" -c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -movflags +faststart "$OUT"
echo "OK $OUT"
