import webbrowser
import subprocess
import platform

def open_url(url, browser='chrome', fullscreen=False):
    """
    Opens a URL in the specified browser.
    If fullscreen is True, attempts to open in kiosk mode (works best on Windows/Chrome).
    """
    print(f"Opening {url} in {browser} (Fullscreen: {fullscreen})")
    
    if platform.system() == "Windows" and browser == 'chrome':
        try:
            cmd = ['start', 'chrome']
            if fullscreen:
                cmd.append('--kiosk')
            cmd.append(url)
            subprocess.Popen(cmd, shell=True)
            return True
        except Exception as e:
            print(f"Failed to open chrome via subprocess: {e}")
    
    # Fallback to default webbrowser module
    webbrowser.open(url)
    return True
