import copy
from pathlib import Path

import pytest
import yaml

EXEMPLE = Path(__file__).resolve().parent.parent / "exemples" / "alliance-exemple.yaml"
_DONNEES = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def donnees():
    """Copie modifiable de l'exemple neutre."""
    return copy.deepcopy(_DONNEES)
