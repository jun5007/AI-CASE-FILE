
from v4_compact_actor_game_app import (
    app,
    game,
    unified_transport
)

import final_runtime_recovery_v1 as recovery
from resident_vlm_client import get_default_client

recovery.install()

@app.get("/api/final-recovery-status")
def final_recovery_status():

    return {
        "revision": "V4-R4-Final-Recovery-V1",
        "compact_actor_preserved": True,
        "minimum_vlm_free_mib": 6000,
        "vlm_memory_fraction": 0.42,
        "scene_worker": "v4",
        "object_worker": "v3",
        "ocr_worker": "v2",
        "server_evidence_mapping": True,
        "original_grounding_preserved": True,
        "original_security_validation_preserved": True,
        "mapping_statistics": dict(
            recovery.MAPPING_STATS
        ),
        "additional_training": False,
        "full_integration_verified": False,
        "resident_vlm_worker": get_default_client().status()
    }
