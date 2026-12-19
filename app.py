import os
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
from data import generate_invoices
from memory import Memory
from pipeline import process

st.set_page_config(page_title="LedgerMind", layout="wide")
st.title("LedgerMind: an AP exception agent that remembers")
st.caption("Invoice exceptions arrive. The agent recalls how your team resolved similar ones, decides, or escalates when it has no precedent.")

if "mem" not in st.session_state:
    st.session_state.mem = Memory()
    st.session_state.invoices = generate_invoices()
    st.session_state.rows = []
    st.session_state.i = 0
mem, invoices, rows = st.session_state.mem, st.session_state.invoices, st.session_state.rows

with st.sidebar:
    use_memory = st.toggle("Memory ON (Hindsight recall)", value=True)
    st.write(f"Backend: **{mem.backend}**")
    st.write(f"LLM: **{'Groq ' + os.getenv('GROQ_MODEL', 'openai/gpt-oss-120b') if os.getenv('GROQ_API_KEY') else 'offline stub'}**")
    st.write(f"Processed: {st.session_state.i}/{len(invoices)}")
    n = st.number_input("Batch size", 1, 20, 5)
    if st.button("Process next invoice", type="primary"):
        if st.session_state.i < len(invoices):
            rows.append(process(invoices[st.session_state.i], mem, use_memory)); st.session_state.i += 1
    if st.button(f"Process next {n}"):
        for _ in range(int(n)):
            if st.session_state.i < len(invoices):
                rows.append(process(invoices[st.session_state.i], mem, use_memory)); st.session_state.i += 1
        st.rerun()
    st.caption("Tip for the demo: run a few with memory ON, then compare a repeat vendor with memory OFF.")

if rows:
    df = pd.DataFrame(rows)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Auto-resolved", f"{df['auto'].mean():.0%}")
    c2.metric("Decision accuracy", f"{df['correct'].mean():.0%}")
    c3.metric("Escalated to humans", int((~df['auto']).sum()))
    auto_df = df[df["auto"]]
    c4.metric("Auto-precision", f"{auto_df['correct'].mean():.0%}" if len(auto_df) else "n/a")
    st.subheader("Learning curve")
    df["auto_rate_(rolling 5)"] = df["auto"].astype(float).rolling(5, min_periods=1).mean()
    df["accuracy_(rolling 5)"] = df["correct"].astype(float).rolling(5, min_periods=1).mean()
    st.line_chart(df.set_index("id")[["auto_rate_(rolling 5)", "accuracy_(rolling 5)"]])

    st.subheader("Latest decision")
    r = rows[-1]
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{r['id']} · {r['vendor']}** · `{r['type']}` · variance {r['variance']:+.1f}%")
        st.markdown(f"Agent: **{r['agent_decision']}** → Final: **{r['final']}** by *{r['resolver']}*")
        st.info(r["reason"])
        if r["cited"]:
            st.success("Memory cited: " + r["cited"])
    with b:
        st.markdown("**Memory inspector: what the agent recalled**")
        for m in r["recalled"] or ["(nothing recalled, so the agent had no precedent)"]:
            st.write("• " + m)
        st.markdown("**Newly retained**")
        st.write(r["stored"])

    st.subheader("History")
    st.dataframe(df[["id", "vendor", "type", "variance", "agent_decision", "final", "resolver", "correct"]], use_container_width=True)

    st.subheader("What has the agent learned? (Hindsight reflect)")
    q = st.text_input("Ask memory", "What patterns do you see per vendor and which approver handles what?")
    if st.button("Reflect"):
        with st.spinner("Reflecting..."):
            st.write(mem.reflect(q))
else:
    st.write("Use the sidebar to process the first invoice.")