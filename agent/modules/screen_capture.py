import base64
from io import BytesIO

try:
    import mss
    from PIL import Image
    has_mss = True
except ImportError:
    has_mss = False

def capture_screen_base64():
    """
    Captures the primary monitor, resizes and compresses it, 
    and returns a base64 encoded JPEG string.
    """
    if not has_mss:
        return "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==" # Dummy Red Pixel

    with mss.mss() as sct:
        # Capture primary monitor
        monitor = sct.monitors[1]
        sct_img = sct.grab(monitor)
        
        # Convert to PIL Image
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        
        # Resize to save bandwidth (e.g. 720p or lower)
        img.thumbnail((1280, 720))
        
        # Save to BytesIO as JPEG
        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=60)
        
        # Encode to Base64
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
