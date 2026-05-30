# 🛡️ CYSTAR Forensic Core: Multi-Layer Document Verification Engine

An enterprise-grade digital forensic pipeline designed to detect document forgery, AI-generated synthetic assets, and manual image tampering. Built for the IITM RI Selection Task.

## 🚀 Architectural Overview
Unlike standard "wrapper" apps, this engine utilizes a **Router-Based Multi-Vertical Architecture**. It fuses deterministic computer vision mathematics with specialized deep learning models to calculate a weighted Global Fraud Matrix Index.

### The 5 Forensic Verticals (Modules Implemented)
1. **AI Deepfake Core (Siglip-2 ViT):** Analyzes high-frequency pixel structures to detect generative AI synthesis.
2. **Visual Forensics (Adaptive ELA):** Utilizes OpenCV Error Level Analysis to expose copy-move forgery and localized compression anomalies.
3. **Text & Layout Alignment:** Maps OCR bounding box contours to detect manual micro-line text shifting.
4. **Metadata Traces:** Parses structural EXIF/header data for software modification signatures.
5. **Security Feature Scanner:** Analyzes Laplacian variance for secure paper watermarks and structural integrity.

---

## 🔒 Security & Best Practices
* **Magic Byte Validation:** Bypasses extension spoofing by explicitly checking binary hex headers (e.g., `%PDF`, `\x89PNG`) before processing.
* **File Size Guardrails:** Hard-capped memory allocation to prevent DDOS payload attacks.
* **Asynchronous Background Processing:** Heavy ML tensor operations are decoupled from the HTTP thread, using a polling state machine to prevent timeout crashes.
* **API Rate-Limit Defensive Fallbacks:** If the LLM quota is exhausted (429 Error), the system gracefully degrades to a deterministic, hardcoded rule-based narrative without failing.

---

## 🛠️ Tech Stack
* **Frontend:** Next.js 14, TypeScript, Tailwind CSS, Recharts.
* **Backend:** FastAPI, Python, Uvicorn.
* **Computer Vision & ML:** OpenCV, Pillow, PyTorch, Hugging Face Transformers.
* **Explainable AI:** Google Gemini 2.5 Flash (`google-genai` SDK).

---

## 💻 Local Setup Instructions

### 1. Backend Setup
```bash
cd backend
python -m venv venv
# Windows: .\venv\Scripts\Activate.ps1
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
# Set your GEMINI_API_KEY in backend/.env
uvicorn main:app --reload

