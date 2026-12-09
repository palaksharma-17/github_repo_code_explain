"""
Generates the approved geometric favicon set using supersampled PIL rendering:
- icon.svg & favicon.svg (Vector SVG)
- apple-touch-icon.png (180x180)
- icon-192.png (192x192)
- icon-512.png (512x512)
- favicon.ico (16x16, 32x32, 48x48)
"""
import os
from PIL import Image, ImageDraw

PUBLIC_DIR = r"c:\github_codeexplainer\frontend\public"
os.makedirs(PUBLIC_DIR, exist_ok=True)

# 1. Write the vector SVG files
SVG_CONTENT = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <rect width="64" height="64" rx="14" fill="#0f0f0f"/>
  <rect x="1" y="1" width="62" height="62" rx="13" fill="none" stroke="#2a2a2a" stroke-width="2"/>
  <!-- Code chevron prompt -->
  <path d="M18 20 L30 32 L18 44" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
  <!-- Citation beacon indicator -->
  <rect x="37" y="20" width="8" height="24" rx="3" fill="#3b82f6"/>
</svg>
'''

with open(os.path.join(PUBLIC_DIR, "icon.svg"), "w", encoding="utf-8") as f:
    f.write(SVG_CONTENT)

with open(os.path.join(PUBLIC_DIR, "favicon.svg"), "w", encoding="utf-8") as f:
    f.write(SVG_CONTENT)

print("Saved icon.svg and favicon.svg")

def render_mark(target_size: int) -> Image.Image:
    # 4x supersampling for high fidelity antialiasing
    scale = 4
    size = target_size * scale
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    r = int(0.22 * size)
    # Background tile
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=(15, 15, 15, 255))
    
    # Border
    bw = max(2, int(0.03 * size))
    draw.rounded_rectangle([bw // 2, bw // 2, size - 1 - bw // 2, size - 1 - bw // 2], radius=r, outline=(42, 42, 42, 255), width=bw)

    # Chevron '>'
    stroke_w = max(2, int(0.08 * size))
    p1 = (int(0.28 * size), int(0.31 * size))
    p2 = (int(0.47 * size), int(0.50 * size))
    p3 = (int(0.28 * size), int(0.69 * size))
    
    draw.line([p1, p2], fill=(255, 255, 255, 255), width=stroke_w, joint="round")
    draw.line([p2, p3], fill=(255, 255, 255, 255), width=stroke_w, joint="round")
    # Add rounded end caps
    cap_r = stroke_w // 2
    for p in (p1, p2, p3):
        draw.ellipse([p[0] - cap_r, p[1] - cap_r, p[0] + cap_r, p[1] + cap_r], fill=(255, 255, 255, 255))

    # Citation beacon rectangle
    bx1 = int(0.58 * size)
    by1 = int(0.31 * size)
    bx2 = int(0.70 * size)
    by2 = int(0.69 * size)
    beacon_r = max(2, int(0.045 * size))
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=beacon_r, fill=(59, 130, 246, 255))

    # Resize down with Lanczos resampling
    return im.resize((target_size, target_size), Image.Resampling.LANCZOS)

# Render and save all target dimensions
img_512 = render_mark(512)
img_512.save(os.path.join(PUBLIC_DIR, "icon-512.png"), "PNG")
print("Saved icon-512.png")

img_192 = render_mark(192)
img_192.save(os.path.join(PUBLIC_DIR, "icon-192.png"), "PNG")
print("Saved icon-192.png")

img_180 = render_mark(180)
img_180.save(os.path.join(PUBLIC_DIR, "apple-touch-icon.png"), "PNG")
print("Saved apple-touch-icon.png")

# Generate multi-size favicon.ico (16, 32, 48)
ico_sizes = [(16, 16), (32, 32), (48, 48)]
ico_imgs = [render_mark(s[0]) for s in ico_sizes]
ico_imgs[0].save(
    os.path.join(PUBLIC_DIR, "favicon.ico"),
    format="ICO",
    sizes=ico_sizes,
    append_images=ico_imgs[1:]
)
print("Saved favicon.ico with sizes (16, 32, 48)")
