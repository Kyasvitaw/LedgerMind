# LedgerMind: an accounts-payable agent that learns with Hindsight

Invoice exceptions (price mismatches, missing PO numbers, duplicates) normally need a senior clerk who remembers
how each vendor has been handled before. LedgerMind uses **Hindsight** memory so an agent learns the same way,
and a small safety guard keeps it from auto-resolving cases where the right answer is still uncertain.

<img width="1920" height="1080" alt="ledgermind" src="https://github.com/user-attachments/assets/52ad6bed-aa97-44ea-9cf4-216c79b8d8f1" />


## How it works
invoice → recall (Hindsight) → guard → LLM decides or explains → human resolves escalations → retain

| Step | Where | Purpose |
|---|---|---|
| `retain` | `memory.py::retain` | Store each resolved case (vendor, type, variance, decision, approver, reason) in Hindsight, and its numbers in a structured ledger |
| `recall` | `memory.py::recall` | Fetch how similar exceptions were resolved, including the variance in the query |
| `reflect` | `memory.py::reflect` | Summarise vendor and approver patterns in the UI |
| `guard` | `agent.py::guard` | Decide whether the agent may auto-resolve (see below) |

### The guard
Hindsight stores and paraphrases text, so exact numbers aren't reliable to parse from recalled memories. The structured
ledger keeps `(vendor, type, variance, decision)` precedents. The agent auto-resolves only if the new variance lies
between precedents that share the same decision, or just beyond a unanimous set (within a 0.5-point margin).
If it falls between precedents with different decisions, the threshold is unknown, so it escalates.
The LLM then writes the explanation, and cannot contradict a precedent-implied decision.

## Results
Measured on the 42 synthetic invoices, fresh Hindsight bank each time:

| Version | Accuracy | Auto-resolved | Auto-precision |
|---|---|---|---|
| Baseline (memory only) | _your number_ | _your number_ | _your number_ |
| With guard | _your number_ | _your number_ | _your number_ |

- **Accuracy** counts human-resolved escalations as correct, so escalating everything scores 100%.
  **Auto-precision** (correct among auto-resolved) together with **auto-resolved %** is the real measure.

## Run it
```bash
pip install -r requirements.txt
cp .env.example .env   # add your Hindsight and Groq keys
streamlit run app.py
```
- Use a **new `HINDSIGHT_BANK_ID` for each experiment**; banks keep memories between runs.
- Groq's free tier has a daily request limit. On a 429 the agent falls back to the guard's decision.
  Change `GROQ_MODEL` to use another model.
- Without keys it runs in offline mode (local memory and a rule-based stub).

## Limitations
- Assumes one monotone threshold per vendor and exception type.
- Synthetic data. A hidden policy in `data.py` stands in for human resolutions.
- The 0.5-point margin was tuned on this data.

## Files
`data.py` synthetic vendors and hidden policy · `memory.py` Hindsight wrapper and ledger · `agent.py` guard and Groq agent ·
`pipeline.py` the loop · `app.py` Streamlit UI
