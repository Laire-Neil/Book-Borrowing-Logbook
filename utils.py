"""Utility functions including QR code generation and date helpers."""
from datetime import datetime, date, timedelta
import qrcode
from io import BytesIO
from PIL import Image, ImageTk, ImageDraw, ImageFont


def today_date_str():
    return date.today().strftime('%Y-%m-%d')


def default_return_date_str(days: int = 7):
    return (date.today() + timedelta(days=days)).strftime('%Y-%m-%d')


def generate_qr(data: str, box_size: int = 6, label: str = None) -> Image.Image:
    """Generate a QR PIL Image. If `label` is provided, render it below the QR code.

    label: optional text (e.g., student id) to draw centered below the QR.
    """
    qr = qrcode.QRCode(box_size=box_size, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white').convert('RGB')

    if not label:
        return img

    # draw label under the QR
    try:
        # choose a font; fallback to default if truetype unavailable
        try:
            font = ImageFont.truetype('arial.ttf', 14)
        except Exception:
            font = ImageFont.load_default()

        draw = ImageDraw.Draw(img)
        # calculate required space for the label
        w, h = img.size
        text_w, text_h = draw.textsize(label, font=font)
        padding = 8
        new_h = h + text_h + padding
        canvas = Image.new('RGB', (w, new_h), 'white')
        canvas.paste(img, (0, 0))
        draw = ImageDraw.Draw(canvas)
        text_x = (w - text_w) // 2
        text_y = h + (padding // 2)
        draw.text((text_x, text_y), label, fill='black', font=font)
        return canvas
    except Exception:
        return img


def qr_to_tk_image(img: Image.Image, max_size=(150, 150)):
    img = img.copy()
    img.thumbnail(max_size)
    return ImageTk.PhotoImage(img)
