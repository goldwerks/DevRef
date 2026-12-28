import os
import sys

if sys.platform.startswith('win'):
    os.environ.setdefault('QT_MEDIA_BACKEND', 'windows')
