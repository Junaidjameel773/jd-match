"""Streamlit front end for the jd-match API.

Run with: uv run streamlit run src/jd_match/ui.py
"""

import os

import requests
import streamlit as st

API_URL = os.environ.get("JD_MATCH_API_URL", "http://localhost:8000").rstrip("/")
TIMEOUT_SECONDS = 180


def error_message(response: requests.Response) -> str:
    """Turn an API error response into one readable line."""
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"API error {response.status_code}: {response.text[:200] or response.reason}"
    if isinstance(detail, list):  # FastAPI validation errors
        detail = "; ".join(
            f"{'.'.join(str(p) for p in e.get('loc', []) if p != 'body') or 'input'}: "
            f"{e.get('msg')}"
            for e in detail
        )
    return f"API error {response.status_code}: {detail}"


def analyze(cv: tuple[str, bytes], jd: tuple[str, bytes] | str, rewrites: bool) -> dict:
    """POST to /analyze/upload. `cv` is (filename, bytes); `jd` is a file tuple or plain text.

    Raises RuntimeError with a readable message on any failure.
    """
    files = {"cv_file": cv}
    data = {"rewrites": str(rewrites).lower()}
    if isinstance(jd, str):
        data["jd_text"] = jd
    else:
        files["jd_file"] = jd
    try:
        response = requests.post(
            f"{API_URL}/analyze/upload", files=files, data=data, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException as e:
        raise RuntimeError(f"Could not reach the API at {API_URL}: {e}") from e
    if not response.ok:
        raise RuntimeError(error_message(response))
    return response.json()


def _input(label: str, key: str):
    """Upload-or-paste widget pair; returns (filename, bytes), pasted text, or None."""
    st.subheader(label)
    upload = st.file_uploader(
        f"Upload {label}", type=["pdf", "docx", "txt", "md"], key=f"{key}_file"
    )
    text = st.text_area(f"...or paste {label}", key=f"{key}_text", height=200)
    if upload is not None:
        return upload.name, upload.getvalue()
    return text.strip() or None


def main() -> None:
    st.set_page_config(page_title="jd-match", layout="wide")
    st.title("jd-match")
    st.caption("Compare your CV against a job description.")

    left, right = st.columns(2)
    with left:
        cv = _input("CV", "cv")
    with right:
        jd = _input("Job description", "jd")
    rewrites = st.checkbox("Suggest rewrites", value=True)

    if not st.button("Analyze", type="primary"):
        return
    if cv is None or jd is None:
        st.error("Provide both a CV and a job description (upload a file or paste text).")
        return
    if isinstance(cv, str):  # pasted CV: the upload endpoint takes the CV as a file
        cv = ("cv.txt", cv.encode())

    try:
        with st.spinner("Analyzing..."):
            result = analyze(cv, jd, rewrites)
    except RuntimeError as e:
        st.error(str(e))
        return

    st.metric("Match score", f"{result['score']} / 100")
    matched_col, missing_col = st.columns(2)
    with matched_col:
        st.subheader("Matched skills")
        st.write(", ".join(result["matched_skills"]) or "None")
    with missing_col:
        st.subheader("Missing skills")
        st.write(", ".join(result["missing_skills"]) or "None")

    if rewrites:
        st.subheader("Suggested rewrites")
        if not result["rewrites"]:
            st.write("No rewrites suggested.")
        for r in result["rewrites"]:
            original, suggested = st.columns(2)
            original.markdown(f"**Original**\n\n{r['original']}")
            suggested.markdown(f"**Suggested**\n\n{r['suggested']}")
            st.caption(r["reason"])
            st.divider()


if __name__ == "__main__":
    main()
