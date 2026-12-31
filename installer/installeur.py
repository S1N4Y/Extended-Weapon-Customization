"""Entry point of the installer. An error that happens before the window opens is shown instead of staying silent.
Licensed under GPL-3.0-only, see licences/GPL-3.0.txt"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import fenetre
    fenetre.main()
except Exception:
    import ctypes, traceback
    t = traceback.format_exc()
    for d in (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), os.environ.get('TEMP', '.')):
        try:
            with open(os.path.join(d, 'journal.txt'), 'a', encoding='utf-8') as f: f.write(t)
            break
        except OSError: pass
    ctypes.windll.user32.MessageBoxW(None, t[-900:], 'EWC', 0x10)
