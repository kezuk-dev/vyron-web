"""Le point d'entrée de Vercel : toutes les adresses /api/* arrivent ici (vercel.json, « rewrites »)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vyron_api.main import create_app  # noqa: E402

app = create_app()
