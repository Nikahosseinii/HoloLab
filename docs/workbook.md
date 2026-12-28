# Your HoloLab workbook

Use this as a sequence of short sessions. The supplied app is an AI-assisted starter. Keep your edits, mistakes and results so you can explain what you personally implemented.

## Session 1 · Change a Python experiment

**Question** · How small can the soft budget be while the adaptive policy avoids both distortion outages and budget overruns?

In Ubuntu, start in the project directory.

~~~bash
cd ~/HoloLab
python3 my_experiment.py
nano my_experiment.py
~~~

1. Find the list named BUDGETS. Change it to the list below. In nano press Ctrl+O, Enter, then Ctrl+X.
   ~~~python
   BUDGETS = [20, 40, 50, 60, 64, 70, 80]
   ~~~
2. Run the script again. Record the smallest tested budget with zero outages and zero overruns. The outage column measures distortion. The over-budget column counts transmissions larger than the target.
3. Look at the cost of a refresh in [the decision rule](../app/experiment.py). Explain why the 60 and 64 kB rows differ.
4. Change SEED from 42 to 7. Repeat. Treat the result as a simulation exercise.

**Your note** · My prediction was ____. My smallest tested passing budget was ____. The policy chose a refresh because ____.

## Session 2 · Build a feature in the backend

Open a second Ubuntu terminal while the server is running.

~~~bash
cd ~/HoloLab
source .venv/bin/activate
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/run-experiment \
  -H 'Content-Type: application/json' \
  -d '{"steps":20,"budget_kb":40,"seed":42}' | python -m json.tool
curl -s http://localhost:8000/results | python -m json.tool
~~~

A client sent three numbers in a POST request. FastAPI validated them, Python ran the simulator and SQLite saved a result. GET reads the saved summary. In the interactive [API docs](http://localhost:8000/docs), try changing steps to 2. Check for HTTP 422. Find the minimum in Settings in app/assistant.py.

**Your implementation** · Add a GET endpoint that reports the number of adaptive outages for an existing run. In app/main.py write a function above the final app.mount call. Use the decorator and return shape below. Fill in the two missing expressions. Use the existing result(run_id) function and count errors strictly above 0.05.

~~~python
@app.get("/results/{run_id}/outages")
def count_outages(run_id: int):
    run = ...  # retrieve the run or return 404
    count = ...  # count adaptive errors above the threshold
    return {"id": run_id, "adaptive_outages": count}
~~~

Save the file, stop the server with Ctrl+C and restart with the launch script. Run the default comparison. Open the new route in the API docs with the ID you just created. Expect 4 adaptive outages. Try an unknown ID. Expect HTTP 404.

**Write a test** · Add a method like this inside ApiTests in tests/test_api.py. The test creates its own run so it does not depend on your history.

~~~python
    async def test_my_outage_route(self):
        run = (await self.c.post("/run-experiment", json={})).json()
        response = await self.c.get(f"/results/{run['id']}/outages")
        self.assertEqual(response.json()["adaptive_outages"], 4)
~~~

~~~bash
python -m unittest discover -v
~~~

<details>
<summary>Hint if you get stuck</summary>

~~~python
run = result(run_id)
count = sum(error > 0.05 for error in run["adaptive"]["errors"])
~~~

A Boolean adds one when true and zero when false. To avoid duplicating the threshold, import OUTAGE_THRESHOLD from app.experiment and use it in the comparison.

</details>

## Session 3 · Measure retrieval quality

Upload a short searchable paper you know well and select only that file. Before asking HoloLab, write down five questions with answers on known **PDF page positions**. Add two questions the paper cannot answer. The default mode returns the highest-ranked passage. Expand its citation to check the source.

| Question | Correct page or none | First page retrieved | Evidence sufficient? | Failure cause |
|---|---|---|---|---|
| Why does the method reuse information? | | | | |
| Your next question | | | | |

Compute top-one page accuracy as correct first pages divided by five. Count false matches on the two unsupported questions separately. A correct page alone does not guarantee relevant evidence.

**Your change** · In app/retrieval.py look at the word windows in split_pages. The default size is 112 and the stride is 92. Try 80 and 60. Restart the server and remove and re-upload the test file so it is split again. Compare the exact same questions. Keep a separate set of new questions to check that improvements transfer.

## Session 4 · Turn retrieval into RAG

Follow [the local model guide](local-ai.md). Try one paper question and one comparison request. Record the tool selected, the answer, and whether the cited text or reported numbers support it. Compare the original questions before and after semantic indexing.

**Useful distinction** · Retrieval finds evidence. Generation writes an answer using that evidence. Tool selection determines which Python function runs. A model can succeed at one step and fail at the next.

An optional research extension is to export one row per paired event from your actual experiment. Use the [CSV exercise](paired.md) and keep results separate from the synthetic runs.

## Session 5 · Package and deploy

If Docker is enabled in your WSL distribution, use this local exercise. Otherwise go directly to the optional [Azure guide](cloud.md) which builds in the cloud. Azure may charge for resources.

~~~bash
cd ~/HoloLab
docker build -t hololab:local .
export HOLO_TOKEN=$(python3 -c "import secrets; print(secrets.token_hex(20))")
docker run --rm -d --name hololab-practice -p 127.0.0.1:8001:8000 -e HOLO_TOKEN hololab:local
~~~

After startup, run the following in the same terminal. Expect 200, 401 and 200 respectively. If a request fails, inspect the container logs before proceeding. The container starts with a clean primer. Uploads and local AI are disabled.

~~~bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/health
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/
curl -s -o /dev/null -w '%{http_code}\n' -u "demo:$HOLO_TOKEN" http://127.0.0.1:8001/
docker stop hololab-practice
unset HOLO_TOKEN
~~~

The Azure instructions use the original archive for a clean demo. If you later deploy your own edits, build a clean source archive and inspect it first. Keep your database, private text and credentials out of the build.

## Portfolio checkpoint

Prepare a short recording. Ask one question and open its source. Run the comparison. Show the endpoint and test you added. Explain one retrieval failure and what you changed. Use a public or synthetic document for anything you share. Describe the starter, your own contributions, model checks and deployment status accurately.
