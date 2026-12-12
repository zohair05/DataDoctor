# 🩺 Data Doctor

**Data Doctor** is an interactive data quality and preprocessing tool that guides datasets from upload and profiling through diagnosis, cleaning, comparison, and export. Built with FastAPI, Pandas, NumPy, SQLite, and an ML/AI engine, it delivers clear before-and-after insights so you can fix data issues with confidence.

---

## ✨ End-to-End Workflow

Data Doctor takes raw datasets through a structured 9-step lifecycle:

```text
Upload → Profile → Measure → Evaluate → Visualize → Diagnose → Clean → Compare → Download
```

1. **Upload:** Ingest CSV/tabular datasets through the web interface and register them in SQLite.
2. **Profile:** Inspect column schemas, data types, row counts, and summary statistics.
3. **Measure:** Quantify missing values, duplicates, outliers, and distribution skew.
4. **Evaluate:** Score overall dataset health and readiness for analytics or ML modeling.
5. **Visualize:** Explore distributions, correlations, and quality anomalies interactively.
6. **Diagnose:** Receive plain-language explanations and actionable recommendations via the AI Explainer & ML Engine.
7. **Clean:** Apply targeted preprocessing and imputation steps with instant feedback.
8. **Compare:** Review side-by-side before-and-after metrics to validate improvements.
9. **Download:** Export your cleaned, production-ready dataset.

---

## 🏗️ System Architecture

```text
User
  │
  ▼
HTML / CSS / JavaScript Frontend
  │
  ▼
FastAPI REST API
  │
  ▼
Profiler / ML Engine / AI Explainer
  │
  ▼
Pandas & NumPy
  │
  ▼
SQLite Registry / Uploaded Files
```

---

## 📁 Project Structure

```text
datadoctor/
├── config.py                     # Application configuration and environment settings
├── database.py                   # SQLite database connection and dataset registry management
├── main.py                       # FastAPI application entry point
├── requirements.txt              # Python dependencies
├── routes/
│   └── api.py                    # REST API endpoints for upload, profiling, cleaning, and export
├── services/
│   ├── dataset_profiler.py       # Statistical profiling and data quality metrics (Pandas/NumPy)
│   ├── llm_explainer.py          # AI-powered plain-language diagnostics and recommendations
│   └── ml_engine.py              # Anomaly detection, baseline evaluation, and preprocessing logic
├── static/
│   ├── app.js                    # Interactive frontend logic, charts, and API integration
│   └── styles.css                # Custom UI styling
└── templates/
    └── index.html                # Main single-page web interface
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.9 or higher
- `pip` package manager

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/<your-username>/datadoctor.git
   cd datadoctor
   ```

2. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate        # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables (optional):**
   If using an external LLM provider in `services/llm_explainer.py`, set your API key before launching:
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```

5. **Run the application:**
   ```bash
   uvicorn main:app --reload
   ```

6. **Open in your browser:**
   Navigate to `http://127.0.0.1:8000` to start diagnosing and cleaning your datasets.

---

## 🛠️ Tech Stack

- **Backend:** FastAPI, Uvicorn
- **Data Processing & ML:** Pandas, NumPy, Scikit-learn
- **AI Diagnostics:** LLM Explainer Service
- **Database:** SQLite
- **Frontend:** HTML5, CSS3, Vanilla JavaScript

---

## 📄 License

This project is licensed under the MIT License. Feel free to use, modify, and distribute it.
