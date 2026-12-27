"""CLI helper for forging new skills directly into .agents and 3way matrix."""
import sys
from pathlib import Path
sys.path.insert(0, '/content')
from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine
from synaptic_ability_forge import SynapticAbilityForge

if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'custom-skill'
    desc = sys.argv[2] if len(sys.argv) > 2 else 'Custom forged skill'
    mat = PersistentSynapticMatrix()
    vec = VectorizationEngine(backend='local_minilm')
    forge = SynapticAbilityForge(mat, vec)
    print(forge.create_entity('skill', name, desc, '## Steps\n1. Execute task.', ingest_matrix=True))
