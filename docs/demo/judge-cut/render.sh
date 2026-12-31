#!/usr/bin/env bash
# Usage: bash docs/demo/judge-cut/render.sh /absolute/path/to/judge-cut.mp4
set -euo pipefail
cd "$(dirname "$0")/../../.."
out=${1:?pass a new absolute MP4 output path}
[[ $out = /* && ! -e $out ]]
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 scripts/verify_evidence.py
# Film the verifier in a disposable local terminal. No login shell or API calls.
export VF_TMP=$tmp
xvfb-run -a -s '-screen 0 1800x800x24' bash <<'CAPTURE'
set -euo pipefail
export HOME=$VF_TMP
unset DBUS_SESSION_BUS_ADDRESS VIRTAX_API VIRTAX_API_KEY
mkdir -p "$HOME/.config/xfce4/terminal"
cat > "$HOME/.config/xfce4/terminal/terminalrc" <<'CONF'
[Configuration]
FontName=DejaVu Sans Mono 26
ColorBackground=#092923
ColorForeground=#f7f8ef
MiscMenubarDefault=FALSE
ScrollingBar=TERMINAL_SCROLLBAR_NONE
CONF
xfce4-terminal --disable-server --hide-menubar --hide-toolbar --hide-borders --font="DejaVu Sans Mono 12" --geometry=100x18+0+0 --command="bash --noprofile --norc -i" &
term=$!
win=$(timeout 8 xdotool search --sync --onlyvisible --class xfce4-terminal | head -1)
xdotool windowfocus "$win"
xdotool type --delay 8 "PS1='$ '; clear"
xdotool key Return
sleep 0.4
ffmpeg -loglevel error -f x11grab -framerate 24 -video_size 1600x480 -i "$DISPLAY" -t 4.5 -threads 3 -c:v libx264 -preset ultrafast -crf 10 "$VF_TMP/cli.mp4" &
rec=$!
sleep 0.5
xdotool type --delay 58 'python3 scripts/verify_evidence.py'
xdotool key Return
wait "$rec"
kill "$term" 2>/dev/null || true
CAPTURE
# Keep the original narration and caption rail. Cut to actual terminal pixels.
ffmpeg -loglevel error -threads 3 -i evidence/cluster-2026-12-26/winning-proof.mp4 \
  -threads 2 -ss 66.55 -t 3 -i evidence/cluster-2026-12-26/live-run.mp4 -i "$tmp/cli.mp4" \
  -filter_complex "[1:v]fps=24,crop=1080:382:160:614,scale=1600:566:flags=lanczos,setpts=PTS-STARTPTS+4.5/TB[live];
    [2:v]crop=600:144:0:0,scale=1600:384:flags=lanczos,setpts=PTS-STARTPTS+77/TB[cli];
    [0:v]drawbox=x=0:y=0:w=iw:h=920:color=0x061e19:t=fill:enable='between(t,4.5,7.49)+between(t,77,81.49)',
    drawtext=font='DejaVu Sans Mono':fontsize=30:fontcolor=0x9dffd3:x=160:y=85:text='VIRTAX FLOW    /    REAL CLUSTER EXCERPT    /    SINGLE GUEST    /    26 DEC':enable='between(t,4.5,7.49)',
    drawtext=font='DejaVu Sans':fontsize=54:fontcolor=white:x=160:y=175:text='Same workload. Two different restores.':enable='between(t,4.5,7.49)',
    drawtext=font='DejaVu Sans Mono':fontsize=30:fontcolor=0x9dffd3:x=160:y=85:text='VIRTAX FLOW    /    TERMINAL CAPTURE    /    OFFLINE':enable='between(t,77,81.49)',
    drawtext=font='DejaVu Sans':fontsize=60:fontcolor=white:x=160:y=180:text='Run the proof offline.':enable='between(t,77,81.49)'[base];
    [base][live]overlay=160:300:eof_action=pass:enable='between(t,4.5,7.49)'[a];
    [a][cli]overlay=160:320:eof_action=pass:enable='between(t,77,81.49)'[v]" \
  -map '[v]' -map 0:a -c:a copy -threads 4 -c:v libx264 -crf 16 -preset veryfast -pix_fmt yuv420p -movflags +faststart "$out"
