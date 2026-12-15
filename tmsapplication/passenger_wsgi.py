import sys
import os

# Force Passenger stdout/stderr to UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Add your project directory to the sys.path
sys.path.insert(0, os.path.dirname(__file__))

# Set the settings module
os.environ["DJANGO_SETTINGS_MODULE"] = "tmsapplication.settings"

# Import Django's WSGI handler
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()