"""
pytest configuration - fix import paths
"""
import sys
from pathlib import Path

# The actual source code is in clinical_pathway_narrator/ (not src/)
# but tests import from src.data.models, so we create an alias
project_root = Path(__file__).parent.parent
clinical_path_path = project_root / "clinical_pathway_narrator"
src_path = project_root / "src"

# Create a virtual 'src' package that points to clinical_pathway_narrator
# This allows tests to import from src.data.models
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

# Also add the clinical_pathway_narrator path
if str(clinical_path_path) not in sys.path:
    sys.path.insert(0, str(clinical_path_path))
