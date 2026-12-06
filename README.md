# html-to-mp4

Renders a CSS/Web Animations-based HTML page to MP4, frame by frame.
The script replaces the browser's clock with one it controls and advances it exactly 1/60 s (or whatever your FPS is) per captured frame, so the output looks the same no matter how slow the capture is.

## Requirements

- Python 3.9+
- ffmpeg in PATH
- Playwright with Chromium

```
pip install playwright
playwright install chromium
```

## Usage

```
python render.py input.html output.mp4 [options]
```

| Option | Default | Description |
|---|---|---|
| `--selector` | `#roll` | CSS selector of the element whose animation defines the video length |
| `--fps` | 60 | Frames per second |
| `--width` / `--height` | 1920 / 1080 | Viewport size (must be even numbers) |
| `--tail` | 8.0 | Seconds to keep recording after the animation ends |
| `--crf` | 16 | x264 quality, 0-51 (lower is better and larger) |
| `--timeout` | 60 | Seconds to wait for the animation to start |

If the output file exists, you are asked before overwriting.
In non-interactive environments the script exits instead.

## Input HTML requirements

- The target element must have a finite CSS animation that starts on page load.
- No user input is simulated (click, scroll, hover).
- Faked time APIs: setTimeout, setInterval, requestAnimationFrame, Date.now, performance.now.
- Math.random uses a fixed seed.
- Timers inside iframes or workers, and <video> playback, are not synchronized.
- Output has no audio.

## Notes

- Rendering takes roughly (frames x 0.1-0.5s).
- Fonts differ per OS. Use web fonts for identical results.
- The page's JavaScript is executed and external resources are loaded.
  Only render HTML you trust.
