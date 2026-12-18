# LedgerMind: an accounts-payable agent that learns with Hindsight

Invoice exceptions (price mismatches, missing PO numbers, duplicates) normally need a senior clerk who remembers
how each vendor has been handled before. LedgerMind uses **Hindsight** memory so the agent learns the same way.

## How Hindsight memory is used
| Operation | Where | Purpose |
|---|---|---|
| `retain` | `memory.py::retain` | After every resolution, store vendor, exception type, variance, decision, approver and reason |
| `recall` | `memory.py::recall` | Before deciding, fetch how similar exceptions were resolved |
| `reflect` | `memory.py::reflect` | Synthesize vendor/approver patterns and show them in the UI |

The agent may only auto-resolve when memory holds a matching precedent (`agent.py`). With no precedent it escalates.
The UI has a **memory ON/OFF toggle** and a **memory inspector** to show the before/after.

## Run it
```bash
pip install -r requirements.txt
cp .env.example .env   # add your Hindsight and Groq keys
streamlit run app.py
```
Without keys it runs in an offline test mode (local memory plus a rule-based stub) so you can check the pipeline.

## Files
- `data.py` synthetic vendors/invoices and the hidden senior-clerk policy used to simulate human resolutions
- `memory.py` Hindsight wrapper · `agent.py` Groq agent · `pipeline.py` the loop · `app.py` Streamlit UI
