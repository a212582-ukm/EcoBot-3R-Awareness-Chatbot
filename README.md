# EcoBot: An Intelligent 3R Awareness and Waste Management Chatbot

EcoBot is a domain-specific chatbot developed for the TTTP2633 Natural Language Computing final group project at Universiti Kebangsaan Malaysia (UKM).

The system integrates intent classification, hybrid Retrieval-Augmented Generation (RAG), LLM-based entity extraction and dialogue management through a Streamlit interface.

## 1. Main Features

- **Educational Question Answering:** Provides guidance on 3R practices, waste management and environmental awareness.
- **Recycling Centre Search:** Searches 1,240 location records in Malaysia and provides Google Maps links.
- **Interactive Quiz:** Provides 40 multiple-choice questions with hints, feedback and scoring.

## 2. Prerequisites

- Python 3.12 (recommended)
- Git
- Visual Studio Code or GitHub Codespaces
- Groq API key from https://console.groq.com/keys
- Internet connection

## 3. Execution Instructions

### Method A: Fresh GitHub Codespace

**Step 1: Create a Codespace**

Open the GitHub repository, click **Code > Codespaces > Create codespace on main**.

**Step 2: Create and activate a virtual environment**

```bash
python -m venv .venv
source .venv/bin/activate
```

**Step 3: Install dependencies**

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Step 4: Configure the Groq API key**

Create a `.env` file in the project root directory and insert:

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

Replace the placeholder with your actual API key.

**Step 5: Run the application**

```bash
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Open the **Ports** tab and select **Open in Browser** for port `8501`.

### Method B: Local VS Code (Windows)

**Step 1: Clone the repository**

Open PowerShell and run:

```powershell
git clone https://github.com/a212582-ukm/EcoBot-3R-Awareness-Chatbot.git
cd EcoBot-3R-Awareness-Chatbot
code .
```

**Step 2: Create and activate a virtual environment**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Step 3: Install dependencies**

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Step 4: Configure the Groq API key**

Create a `.env` file in the project root directory and insert:

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

Replace the placeholder with your actual API key.

**Step 5: Run the application**

```powershell
python -m streamlit run app.py
```

Open http://localhost:8501 in your browser.

### Method C: Update an Existing Local Repository

If the repository has already been cloned, open the existing project folder in VS Code.

Ensure important local changes are committed or backed up before pulling.

```powershell
git pull origin main
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Ensure the existing `.env` file contains a valid Groq API key.

Open http://localhost:8501 in your browser.

## 4. Example Queries

| Function | Example Query |
|---|---|
| Educational Question | How can I reduce plastic waste at home? |
| Recycling Centre Search | Where can I recycle electronics in Kajang? |
| Interactive Quiz | Start a 3R quiz. |

## 5. Important Notes

- The trained intent classifier and RAG artefacts are included in the repository. Running the development notebooks is not required to launch EcoBot.
- The embedding model may be downloaded automatically during the first execution.
- Do not share or commit the `.env` file containing your API key.
- Press `Ctrl + C` in the terminal to stop the application.
- Recycling centre information is based on the available dataset and is not verified in real time.