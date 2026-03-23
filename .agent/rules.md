# Project Rules: Dependency Management

> [!IMPORTANT]
> **Rule: Local Dependencies Only**
> 1. All libraries, tools, and dependencies MUST be installed locally within the project directory (e.g., `seo-orchestrator/`).
> 2. **Python:** Use a local virtual environment (`venv/`) and track all requirements in `requirements.txt`.
> 3. **Node/CLI Tools:** Any Node-based tools (like `lighthouse`) MUST be installed locally via `npm` and tracked in `package.json`.
> 4. **No Global Installs:** Avoid using `-g` or global system packages. The repository must be fully self-contained so that a fresh pull and a bootstrap script results in a working environment.
> 5. **Documentation:** Always provide a clear `requirements.txt` and `package.json` for every component.

---

## Bootstrap Procedure

To initialize a fresh clone to "working speed":

```bash
cd seo-orchestrator

# 1. Python Environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Node Tools
npm install
```
