# 🩺 Data Doctor

**Data Doctor** is an interactive data quality and preprocessing tool that guides datasets from upload and profiling through diagnosis, cleaning, comparison, and export. Built with FastAPI, Pandas, NumPy, SQLite, and a local ML/AI engine, it delivers clear before-and-after insights so you can fix data issues with confidence.

## ✨ End-to-End Workflow

Data Doctor takes raw datasets through a structured 9-step lifecycle:

```
Upload → Profile → Measure → Evaluate → Visualize → Diagnose → Clean → Compare → Download
```

1. **Upload:** Ingest CSV/tabular datasets through the web interface and register them in SQLite.
2. **Profile:** Inspect column schemas, data types, row counts, and summary statistics.
3. **Measure:** Quantify missing values, duplicates, outliers, and distribution skew.
4. **Evaluate:** Score overall dataset health and readiness for analytics or ML modeling.
5. **Visualize:** Explore distributions, correlations, and quality anomalies interactively.
6. **Diagnose:** Receive plain-language explanations and actionable recommendations via the local Ollama (`mistral`) AI Explainer & ML Engine.
7. **Clean:** Apply targeted preprocessing and imputation steps with instant feedback.
8. **Compare:** Review side-by-side before-and-after metrics to validate improvements.
9. **Download:** Export your cleaned, production-ready dataset.

## 🏗️ System Architecture

```
User
  │
  ▼
HTML / CSS / JavaScript Frontend
  │
  ▼
FastAPI REST API
  │
  ▼
Profiler / ML Engine / AI Explainer (Ollama - Mistral)
  │
  ▼
Pandas & NumPy
  │
  ▼
SQLite Registry / Uploaded Files
```

## 📁 Project Structure

```
datadoctor/
├── config.py                     # Application configuration and environment settings
├── database.py                   # SQLite database connection and dataset registry management
├── main.py                       # FastAPI application entry point
├── requirements.txt              # Python dependencies
├── routes/
│   └── api.py                    # REST API endpoints for upload, profiling, cleaning, and export
├── services/
│   ├── dataset_profiler.py       # Statistical profiling and data quality metrics (Pandas/NumPy)
│   ├── llm_explainer.py          # Local Ollama (Mistral) plain-language diagnostics and recommendations
│   └── ml_engine.py              # Anomaly detection, baseline evaluation, and preprocessing logic
├── static/
│   ├── app.js                    # Interactive frontend logic, charts, and API integration
│   └── styles.css                # Custom UI styling
└── templates/
    └── index.html                # Main single-page web interface
```

## 🚀 Getting Started

### Prerequisites

* Python 3.9 or higher
* `pip` package manager
* [Ollama](https://ollama.com/) installed locally for AI diagnostics (no external API keys required)

### Installation & Setup

1. **Install Ollama and pull the Mistral model:**
   Download and install Ollama from [ollama.com](https://ollama.com/), then pull and start the `mistral` model in your terminal:
   ```bash
   ollama pull mistral
   ollama run mistral
   ```
   *(Keep Ollama running in the background so Data Doctor can connect to it locally.)*

2. **Clone the repository:**
   ```bash
   git clone https://github.com/<your-username>/datadoctor.git
   cd datadoctor
   ```

3. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate        # On Windows: venv\Scripts\activate
   ```

4. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run the application:**
   ```bash
   uvicorn main:app --reload
   ```

6. **Open in your browser:**
   Navigate to `http://127.0.0.1:8000` to start diagnosing and cleaning your datasets.

## 🛠️ Tech Stack

* **Backend:** FastAPI, Uvicorn
* **Data Processing & ML:** Pandas, NumPy, Scikit-learn
* **Local AI Diagnostics:** Ollama (`mistral`)
* **Database:** SQLite
* **Frontend:** HTML5, CSS3, Vanilla JavaScript

## 📄 License

This project is licensed under the MIT License. Feel free to use, modify, and distribute it.
