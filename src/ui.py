from fastapi.responses import HTMLResponse


UI_HTML = """
<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>RAG Testing App</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 0; background: #f5f7fb; color: #14213d; }
    .app { max-width: 900px; margin: 0 auto; padding: 24px; }
    .card { background: white; border-radius: 16px; padding: 20px; box-shadow: 0 10px 25px rgba(0,0,0,0.08); margin-bottom: 20px; }
    h1, h2 { margin-top: 0; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }
    label { display: block; font-weight: 600; margin-bottom: 8px; }
    input, select, button { width: 100%; padding: 10px; border-radius: 10px; border: 1px solid #d3d7e2; margin-bottom: 12px; }
    button { background: #2563eb; color: white; border: none; cursor: pointer; font-weight: 700; }
    .pill { display: inline-block; background: #e8f0ff; color: #1d4ed8; padding: 6px 10px; border-radius: 999px; font-size: 0.9rem; margin-right: 8px; }
  </style>
</head>
<body>
  <div class=\"app\">
    <div class=\"card\">
      <h1>RAG Testing App</h1>
      <p>Upload files, choose a model and database, then run a RAG evaluation and review the results.</p>
      <div class=\"pill\">Upload files</div>
      <div class=\"pill\">Select model</div>
      <div class=\"pill\">Run Test</div>
    </div>

    <div class=\"card\">
      <h2>Configuration</h2>
      <form id=\"config-form\">
        <label>Files</label>
        <input type=\"text\" placeholder=\"sample.pdf, notes.txt\" />
        <label>Model</label>
        <select>
          <option>gemini-2.0-flash</option>
          <option>gemini-2.0-flash-lite</option>
        </select>
        <label>Database</label>
        <select>
          <option>faiss</option>
          <option>chromadb</option>
        </select>
        <button type=\"submit\">Run Test</button>
      </form>
    </div>

    <div class=\"card\">
      <h2>Results</h2>
      <p id=\"result-status\">No run started yet.</p>
    </div>
  </div>
</body>
</html>
"""


def get_ui_html() -> HTMLResponse:
    return HTMLResponse(content=UI_HTML)
