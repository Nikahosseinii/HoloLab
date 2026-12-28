# HoloLab

A hands-on Python research assistant for holographic communication. Ask questions about a searchable PDF, compare two transmission policies, and export results for analysis. The included primer and simulator are teaching examples. Bring your own paper or measured data when you are ready.

**First goal** · Find the smallest budget in a short list that gives zero adaptive outages **and** zero budget overruns on the same synthetic motion. Then check whether your finding survives a different random seed.

## Start on Windows with WSL2 and Ubuntu

Use your **Ubuntu terminal** for the commands. Python 3.10 or newer is required. A browser on Windows is enough for the interface. The first installation uses the internet. You can run the simulator without installing any packages.

1. Save the original zip to Windows. In Ubuntu, run the following two commands.

   ~~~bash
   cd ~
   explorer.exe .
   ~~~

2. Copy **HoloLab.zip** into the folder that opens. Keep the zip intact. Back in Ubuntu, extract once and run the first experiment.

   ~~~bash
   python3 -m zipfile -e HoloLab.zip .
   cd ~/HoloLab
   python3 my_experiment.py
   ~~~

   The 40 kB row should show **12.5% fixed outages and 3.3% adaptive outages**. You have just run your first comparison. If you already extracted the folder, simply enter the folder containing this README.

3. Launch the web app from the same folder.

   ~~~bash
   bash start.sh
   ~~~

   The script creates a private Python environment in this folder, installs the dependencies and starts FastAPI. If Ubuntu says it cannot create the environment, run the following and retry.

   ~~~bash
   sudo apt update
   sudo apt install -y python3-venv
   bash start.sh
   ~~~

4. Leave that terminal open. In your Windows browser visit [HoloLab](http://localhost:8000). Click **Ask HoloLab** with the prefilled question and expand source [1]. In **Experiment**, click **Run comparison**. Download a report and check **Run history**.

Press **Ctrl+C** to stop the server. On another day just run the two commands below. Re-extracting the original zip may overwrite your edits.

~~~bash
cd ~/HoloLab
bash start.sh
~~~

## Learn by changing one thing at a time

| Session | What you do | What you should be able to show |
|---|---|---|
| 1 · Python | Add budgets to [my_experiment.py](my_experiment.py), then change the seed. | A table and your explanation of the tradeoff. |
| 2 · Backend and REST | Inspect [the live API](http://localhost:8000/docs), try invalid data and add a new endpoint. | One new Python function and a passing test you wrote. |
| 3 · Retrieval | Upload a real paper. Prepare five questions with known answers and two unrelated ones. | A record of correct page hits and false positives. |
| 4 · Local RAG and tools | Follow [Local AI](docs/local-ai.md). Compare search alone against cited drafts. | An actual model trace and a manually verified answer. |
| 5 · Deployment | Use Docker locally, then optionally try [Azure](docs/cloud.md) and remove the demo. | A running container. Claim cloud deployment only after a successful live check. |

**Open [the lab workbook](docs/workbook.md) for exact exercises, hints, commands and a results template.** If you only have time for one session, start with the budget experiment.

## How the pieces fit

- The browser sends JSON to [FastAPI](app/main.py). [Request validation and routing](app/assistant.py) decide which of two tools to use. Settings on the Experiment tab control runs, including those requested in a question. Numbers typed into a question do not override the controls.
- [Retrieval](app/retrieval.py) splits searchable PDFs into overlapping passages without crossing physical PDF pages. It ranks word vectors with TF-IDF and cosine similarity. The default answer is an excerpt. Scores rank passages and do not express probability of correctness.
- **Local AI** adds [Ollama](app/ollama.py) tool selection and cited generation. Optional [indexing](app/embed.py) stores dense embeddings alongside the text. This is a small exact scan in SQLite and Python. It is suitable for a few papers. The app does not need a vector database server.
- The [synthetic simulator](app/experiment.py) uses an explicit scoring rule. It does not implement the full active inference controller, run MVDream or measure an actual network. See [the equations and baseline](docs/experiment.md). Use [the paired CSV lab](docs/paired.md) for your own results.
- [SQLite](app/storage.py) stores extracted text, optional embeddings and the newest 100 synthetic runs under data/. It does not keep chat history or a separate copy of the source PDF. Removing a document removes its searchable passages and vectors. The database is local and unencrypted. Keep private papers and data outside version control.

## Testing

In a second Ubuntu terminal, once setup is complete, run

~~~bash
cd ~/HoloLab
source .venv/bin/activate
python -m unittest discover -v
~~~

Tests use isolated temporary storage and simulated model responses. They include a two-page PDF, fallback when the model is offline, rejected tool names, simulation checks, CSV exports and demo access control. A passing test suite cannot establish real model answer quality.

## Troubleshooting

- **File not found** · Check the folder with the command below. File names on Ubuntu are case sensitive. Some browsers append a number to a repeated download. Rename the zip before extracting.
  ~~~bash
  ls -l ~/HoloLab.zip
  ~~~
- **Port 8000 busy** · After installation, run the following and use port 8001 in all links.
  ~~~bash
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
  ~~~
- **Browser cannot connect** · Check the server terminal for errors, then try the following in a second Ubuntu window. For Windows connectivity see [Microsoft's WSL networking guide](https://learn.microsoft.com/en-us/windows/wsl/networking).
  ~~~bash
  curl http://127.0.0.1:8000/health
  ~~~
- **No useful source** · Select one document and ask for specific terms. Start with a short text-based paper under 15 MiB, 350 pages and 1.2 million extracted characters. Use trusted documents. Scans need OCR first. Tables, equations and two-column PDFs may extract poorly. TXT files must be UTF-8.
- **Tools missing** · The built-in page works offline after installation. The optional FastAPI docs page loads Swagger assets from a CDN. The workbook includes curl examples if the interactive docs cannot load.

This is a single-user learning project. Keep the local server bound to loopback. The container is a password-protected, synthetic-only demo with uploads and model calls disabled. No credentials or cloud accounts are bundled.
