def rel_lum(hex_str):
    hex_str = hex_str.lstrip('#')
    rgb = [int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

def contrast(hex1, hex2):
    l1 = rel_lum(hex1)
    l2 = rel_lum(hex2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

print("Dark mode background: #0f0f0f")
print(f"Old tertiary (#737373) vs #0f0f0f: {contrast('#737373', '#0f0f0f'):.2f}:1")
print(f"New tertiary (#8e8e8e) vs #0f0f0f: {contrast('#8e8e8e', '#0f0f0f'):.2f}:1")
print(f"New tertiary (#949494) vs #0f0f0f: {contrast('#949494', '#0f0f0f'):.2f}:1")

print("\nAccent button:")
print(f"#ffffff on #3b82f6 (old dark accent): {contrast('#ffffff', '#3b82f6'):.2f}:1")
print(f"#0f0f0f on #3b82f6: {contrast('#0f0f0f', '#3b82f6'):.2f}:1")
print(f"#ffffff on #2563eb: {contrast('#ffffff', '#2563eb'):.2f}:1")
print(f"#ffffff on #1d4ed8: {contrast('#ffffff', '#1d4ed8'):.2f}:1")
print(f"#0a0a0a on #60a5fa: {contrast('#0a0a0a', '#60a5fa'):.2f}:1")
