import os
import json
import hashlib
import argparse
import colorsys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageColor
import ebooklib
from ebooklib import epub

# --- CONFIGURATION ---
COLOR_DB_FILE = "fandom_colors.json"
COVER_SIZE = (1000, 1500)
MARGIN = 50 
BORDER_THICKNESS = 6

class CoverGenerator:
    def __init__(self, db_path):
        self.db_path = db_path
        self.colors = self._load_db()

    def _load_db(self):
        if not os.path.exists(self.db_path):
            return {}
        try:
            with open(self.db_path, "r", encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_db(self):
        try:
            with open(self.db_path, "w", encoding='utf-8') as f:
                json.dump(self.colors, f, indent=4)
        except Exception as e:
            print(f"  - Error saving database: {e}")

    def _darken_color(self, hex_color, factor=0.20):
        """Returns a slightly darker version of the hex color (clamped to avoid pitch black)."""
        rgb = ImageColor.getrgb(hex_color)
        h, l, s = colorsys.rgb_to_hls(rgb[0]/255.0, rgb[1]/255.0, rgb[2]/255.0)
        # Apply subtler darkening
        l = max(0.1, l - factor)
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return '#{:02x}{:02x}{:02x}'.format(int(r*255), int(g*255), int(b*255))

    def get_colors(self, subjects):
        # AO3 Metadata: [0] Rating, [1] Category, [2] Fandom
        primary_fandom = subjects[2] if len(subjects) > 2 else "Unknown"
        
        if primary_fandom in self.colors:
            top_color = self.colors[primary_fandom]
        else:
            print(f"  - Fandom '{primary_fandom}' not in DB. Generating new color...")
            hash_val = int(hashlib.md5(primary_fandom.encode('utf-8')).hexdigest(), 16)
            hue = hash_val % 360
            # Higher lightness (0.50) and saturation (0.50) for a cleaner look
            h, l, s = hue / 360.0, 0.50, 0.50
            r, g, b = colorsys.hls_to_rgb(h, l, s)
            top_color = '#{:02x}{:02x}{:02x}'.format(int(r*255), int(g*255), int(b*255))
            
            self.colors[primary_fandom] = top_color
            self._save_db()

        return top_color, self._darken_color(top_color)

    def _draw_gradient(self, color1, color2):
        base = Image.new('RGB', (1, 2), color1)
        base.putpixel((0, 1), ImageColor.getrgb(color2))
        return base.resize(COVER_SIZE, resample=Image.BILINEAR)

    def _wrap_text(self, text, font, max_width, draw):
        words = text.split()
        lines = []
        current_line = []
        for word in words:
            test_line = ' '.join(current_line + [word])
            bbox = draw.textbbox((0, 0), test_line, font=font)
            if (bbox[2] - bbox[0]) <= max_width:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        lines.append(' '.join(current_line))
        return [l for l in lines if l.strip()]

    def create_cover(self, title, author, subjects, output_path):
        color_top, color_bottom = self.get_colors(subjects)

        # 1. Background and Border
        img = self._draw_gradient(color_top, color_bottom)
        draw = ImageDraw.Draw(img)
        draw.rectangle([MARGIN, MARGIN, COVER_SIZE[0]-MARGIN, COVER_SIZE[1]-MARGIN], 
                       outline="white", width=BORDER_THICKNESS)

        # 2. Fonts
        font_paths = ["C:/Windows/Fonts/Georgia.ttf", "arial.ttf", "DejaVuSans.ttf", "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
        f_title, f_author = None, None
        for p in font_paths:
            try:
                f_title = ImageFont.truetype(p, 110)
                f_author = ImageFont.truetype(p, 75)
                break
            except: continue
        
        f_title = f_title or ImageFont.load_default()
        f_author = f_author or ImageFont.load_default()

        # 3. Title (Wrapped and placed above center)
        max_w = COVER_SIZE[0] - (MARGIN * 4)
        wrapped_lines = self._wrap_text(title, f_title, max_w, draw)
        
        # Calculate heights for positioning
        line_data = []
        for line in wrapped_lines:
            bbox = draw.textbbox((0, 0), line, font=f_title)
            line_data.append({'text': line, 'w': bbox[2]-bbox[0], 'h': bbox[3]-bbox[1]})
        
        total_h = sum(d['h'] for d in line_data) + (25 * (len(wrapped_lines)-1))
        
        # Start at 40% height for "above center" look
        current_y = (COVER_SIZE[1] * 0.48) - (total_h / 2)

        for d in line_data:
            draw.text(((COVER_SIZE[0]-d['w'])/2, current_y), d['text'], font=f_title, fill="white")
            current_y += d['h'] + 25

        # 4. Author (80% opacity)
        overlay = Image.new("RGBA", COVER_SIZE, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        author_text = f"by {author}"
        abbox = odraw.textbbox((0, 0), author_text, font=f_author)
        aw = abbox[2] - abbox[0]
        
        # Positioned near bottom margin
        odraw.text(((COVER_SIZE[0]-aw)/2, COVER_SIZE[1] - MARGIN - 180), 
                   author_text, font=f_author, fill=(255, 255, 255, 204))
        
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        img.save(output_path, "JPEG", quality=95)

def get_epub_metadata(epub_path):
    import warnings
    warnings.filterwarnings('ignore', category=UserWarning)
    book = epub.read_epub(str(epub_path))
    t = book.get_metadata('DC', 'title')[0][0] if book.get_metadata('DC', 'title') else "Unknown Title"
    a = book.get_metadata('DC', 'creator')[0][0] if book.get_metadata('DC', 'creator') else "Unknown Author"
    s = [sub[0] for sub in book.get_metadata('DC', 'subject')]
    return t, a, s

def process_epub(file_path, generator, manual_cover=None):
    try:
        title, author, subjects = get_epub_metadata(file_path)
        print(f"Processing: {title}")
        
        temp_cover = "temp_cover_gen.jpg"
        if manual_cover:
            target_cover = manual_cover
        else:
            generator.create_cover(title, author, subjects, temp_cover)
            target_cover = temp_cover

        book = epub.read_epub(str(file_path))
        with open(target_cover, 'rb') as f:
            book.set_cover("cover.jpg", f.read())
        
        temp_epub = str(file_path) + ".tmp"
        epub.write_epub(temp_epub, book)
        os.remove(file_path)
        os.rename(temp_epub, file_path)
        
        if not manual_cover and os.path.exists(temp_cover):
            os.remove(temp_cover)
        print("  - Success.")
    except Exception as e:
        print(f"  - Error: {e}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--cover", default=None)
    args = parser.parse_args()
    
    input_path = Path(args.path)
    generator = CoverGenerator(COLOR_DB_FILE)

    if input_path.is_file() and input_path.suffix.lower() == '.epub':
        process_epub(input_path, generator, args.cover)
    elif input_path.is_dir():
        for file in sorted(input_path.glob("*.epub")):
            process_epub(file, generator, args.cover)

if __name__ == "__main__":
    main()