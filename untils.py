"""Utility functions including QR code generation and date helpers."""
from datetime import datetime, date, timedelta
import qrcode
from io import BytesIO
from PIL import Image, ImageTk


def today_date_str():
    return date.today().strftime('%Y-%m-%d')


def default_return_date_str(days: int = 7):
    return (date.today() + timedelta(days=days)).strftime('%Y-%m-%d')


def generate_qr(data: str, box_size: int = 6) -> Image.Image:
    qr = qrcode.QRCode(box_size=box_size, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    return img


def qr_to_tk_image(img: Image.Image, max_size=(150, 150)):
    img = img.copy()
    img.thumbnail(max_size)
    return ImageTk.PhotoImage(img)
