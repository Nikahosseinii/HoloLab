# Add a local model in Ubuntu

Start once you can find the correct passage in the default mode. This optional lab runs the model in the **same WSL Ubuntu environment** as Python. It avoids dependence on Windows-to-WSL networking. Model downloads use several gigabytes of disk space and require internet. CPU inference can be slow. No paid API key is needed.

## 1. Start Ollama

Follow the [official Linux installation guide](https://docs.ollama.com/linux) inside Ubuntu. If you already run Ollama there, keep your existing installation. In a second Ubuntu terminal, check the service.

~~~bash
ollama list
~~~

If the command is installed but cannot reach the server, run the following and leave this terminal open. Use another Ubuntu terminal for the rest of the commands. If the service is already listening you can skip this command.

~~~bash
ollama serve
~~~

## 2. Generate an answer from the retrieved text

~~~bash
ollama pull qwen3:4b
ollama list
~~~

In HoloLab select the primer and enable **Local AI**. Ask “Why does factorized transmission reduce bandwidth?” The first request may take longer while the model loads. Look for **Local AI draft**, a reference such as [1] and the trace beneath the answer. Expand the passage. Does it support every claim? If you see **Top passage**, read the warning. It is possible to get a correct excerpt even when the model is unavailable.

This stage is retrieval-augmented generation (RAG). The system looks up relevant text and includes it in the prompt sent to the local model. The language model does not train on the documents during this process.

## 3. Add semantic retrieval

This step is optional. Upload the papers you want to search before running it.

~~~bash
ollama pull all-minilm
cd ~/HoloLab
.venv/bin/python -m app.embed
~~~

Refresh HoloLab. Select an embedded document, enable **Local AI** again and repeat your question. The trace should now include **Hybrid search**. Run the indexing command again after new uploads. It skips passages that already have vectors. If a selected collection has missing vectors, search uses word overlap until all of it is indexed.

Hybrid ranking combines 45% lexical cosine similarity with 55% of dense cosine similarity above 0.30. These weights and the cutoff are starting points you can test. The app scans stored vectors directly. The model may truncate long or unusual passages. Use a small collection first.

## 4. Observe a tool decision

Set 40 kB, 120 steps and seed 42 in Experiment. Switch to Ask papers and ask “Run a comparison of fixed and adaptive policies.” Look for **Local tool selection** and **Synthetic comparison**. Open the comparison and verify the generated numbers against the table. Test again with a paper question.

The model chooses between two named Python tools. Python ignores model-proposed arguments and uses your validated controls. The assistant sends results to the model in a separate generation call. It never executes model-written code. This is one bounded planning step. If the model does not select a recognized tool the app falls back to simple rules and shows a warning.

Check that citations exist and support the statement. The app checks reference labels, not scientific truth. It can reject bad labels and still miss a claim that misrepresents a valid source. For unreliable results, switch off Local AI and inspect the direct excerpt.

## Diagnose a failure

~~~bash
curl http://127.0.0.1:11434/api/tags
~~~

Confirm both model names appear after the optional indexing step. If the endpoint cannot be reached, make sure Ollama is running inside the same Ubuntu distribution. If your computer runs out of memory, use the default mode. A working Python application and a working model server are two separate checks.

Official references · [Qwen3 4B](https://ollama.com/library/qwen3:4b) · [All-MiniLM](https://ollama.com/library/all-minilm) · [tool calling](https://docs.ollama.com/capabilities/tool-calling) · [embedding API](https://docs.ollama.com/api/embed) · [chat API](https://docs.ollama.com/api/chat)
