import argparse
import math
import pathlib
import shutil
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

INIT = """
(()=>{
let vt=0,id=1,rafs=[];const timers=new Map(),base=new Map();
let s=123456789;Math.random=()=>{s^=s<<13;s>>>=0;s^=s>>>17;s^=s<<5;s>>>=0;return s/4294967296};
performance.now=()=>vt;Date.now=()=>1.7e12+vt;
window.setTimeout=(fn,ms=0,...a)=>{const i=id++;timers.set(i,{t:vt+Math.max(0,ms),fn,a});return i};
window.setInterval=(fn,ms=0,...a)=>{const i=id++,iv=Math.max(1,ms);timers.set(i,{t:vt+iv,fn,a,iv});return i};
window.clearTimeout=i=>timers.delete(i);
window.clearInterval=window.clearTimeout;
window.requestAnimationFrame=fn=>{const i=id++;rafs.push([i,fn]);return i};
window.cancelAnimationFrame=i=>{rafs=rafs.filter(r=>r[0]!==i)};
window.__tick=dt=>{
  vt+=dt;
  for(;;){
    let best=null;for(const [k,v] of timers){if(v.t<=vt&&(!best||v.t<best[1].t))best=[k,v]}
    if(!best)break;
    const [k,v]=best;timers.delete(k);
    if(v.iv){v.t+=v.iv;timers.set(k,v)}
    v.fn(...v.a);
  }
  const q=rafs;rafs=[];q.forEach(r=>r[1](vt));
  for(const a of document.getAnimations()){
    if(!base.has(a)){base.set(a,vt);a.pause();a.currentTime=0}
    else a.currentTime=vt-base.get(a);
  }
};
})();
"""


def parse_args():
    ap = argparse.ArgumentParser(description="Render an HTML animation to MP4 frame by frame.")
    ap.add_argument("html", type=pathlib.Path)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--selector", default="#roll")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--tail", type=float, default=8.0)
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--timeout", type=float, default=60.0)
    return ap.parse_args()


def confirm_overwrite(path):
    if not path.exists():
        return True
    if not sys.stdin.isatty():
        sys.exit(f"Output file already exists: {path}")
    return input(f"'{path}' already exists. Overwrite? [y/N] ").strip().lower() in ("y", "yes")


def main():
    a = parse_args()
    if not a.html.is_file():
        sys.exit(f"HTML file not found: {a.html}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found in PATH")
    if not confirm_overwrite(a.out):
        sys.exit("Aborted")
    if a.out.parent != pathlib.Path(""):
        a.out.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-color-profile=srgb", "--disable-lcd-text", "--font-render-hinting=none"])
        ff = None
        try:
            pg = browser.new_page(viewport={"width": a.width, "height": a.height}, device_scale_factor=1)
            pg.add_init_script(INIT)
            pg.goto(a.html.resolve().as_uri(), wait_until="networkidle")

            deadline = time.time() + a.timeout
            while not pg.evaluate("s=>document.querySelector(s)?.getAnimations().length>0", a.selector):
                if time.time() > deadline:
                    sys.exit(f"Animation on '{a.selector}' did not start within {a.timeout:.0f}s")
                pg.wait_for_timeout(100)

            pg.evaluate("__tick(0)")
            dur = pg.evaluate("s=>document.querySelector(s).getAnimations()[0].effect.getComputedTiming().endTime", a.selector)
            if not isinstance(dur, (int, float)) or not math.isfinite(dur):
                sys.exit("Animation has no finite duration")

            total = int(dur / 1000 * a.fps) + int(a.tail * a.fps)
            dt = 1000 / a.fps
            print(f"{total} frames, about {total / a.fps:.1f}s", flush=True)

            ff = subprocess.Popen([
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-r", str(a.fps), "-movflags", "+faststart", "-f", "mp4", "file:" + str(a.out),
            ], stdin=subprocess.PIPE)

            t0 = time.time()
            for i in range(total):
                pg.evaluate("dt=>__tick(dt)", dt)
                ff.stdin.write(pg.screenshot(type="jpeg", quality=97))
                if i % 20 == 0:
                    el = time.time() - t0
                    eta = el / (i + 1) * (total - i - 1)
                    print(f"{i}/{total}  elapsed {el:.0f}s  eta {eta / 60:.1f}min", flush=True)

            ff.stdin.close()
            if ff.wait() != 0:
                sys.exit("ffmpeg exited with an error")
            print("done", a.out)
        except BrokenPipeError:
            sys.exit("ffmpeg terminated unexpectedly")
        finally:
            if ff and ff.poll() is None:
                ff.kill()
                ff.wait()
            browser.close()


if __name__ == "__main__":
    main()
