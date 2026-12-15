# ResumeMatch AI

An AI-powered resume analysis application that helps job seekers review and improve their resumes based on specific job descriptions.

## Features

- **PDF Resume Upload:** Upload a resume in PDF format.
- **Job Description Matching:** Compare resume content with job-specific keywords.
- **Keyword Analysis:** Identify matching and missing keywords.
- **ATS Readiness Checklist:** Review basic resume formatting and structure.
- **Bullet Point Feedback:** Identify vague descriptions and suggest stronger wording.
- **AI Resume Feedback:** Receive suggestions using the Groq API.
- **Resume Coach Chat:** Ask questions about your resume.
- **Downloadable Reports:** Export resume analysis and AI feedback.

## Technology Stack

- Python
- Streamlit
- PyPDF
- Groq API

## Installation

1. Clone the repository:

   ```bash
  git clone https://github.com/mohdjabeel/ResumeMatch-AI.git
   ```

2. Navigate into the project directory:

   ```bash
   cd ResumeMatch-AI
   ```

3. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

4. Activate the environment on Windows:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## API Configuration

Create a file named `secrets.toml` inside the `.streamlit` directory.

Add your Groq API key:

```toml
GROQ_API_KEY = "your_groq_api_key"
```

Never publish your actual API key.

## Run the Application

```bash
streamlit run app.py
```

## Important Notes

- Currently supports PDF resumes with selectable text.
- Keyword matching is based on extracted text, not semantic understanding.
- ATS readiness is a basic checklist estimate, not a score from a specific ATS platform.
- AI feedback requires a valid Groq API key.

## Project Purpose

ResumeMatch AI aims to make resume evaluation more accessible by helping job seekers identify areas for improvement and better understand how their resumes align with job requirements.