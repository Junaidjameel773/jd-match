from fastapi import FastAPI

from jd_match import __version__

app = FastAPI(title="jd-match", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
