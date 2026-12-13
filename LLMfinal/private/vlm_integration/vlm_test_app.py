from fastapi import FastAPI

from ai_case_file.vlm import VisualAnalyzer
from qwen3_vl_transport import Qwen3VLTransport


transport = Qwen3VLTransport()
analyzer = VisualAnalyzer(transport=transport)

app = FastAPI(
    title="AI CASE FILE - Isolated VLM Test",
    version="0.1.0",
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "environment": "isolated_vlm_test",
        "vlm": analyzer.status().__dict__,
        "production_modified": False,
    }
