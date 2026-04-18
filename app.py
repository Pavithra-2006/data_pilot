import streamlit as st
import pandas as pd
from openai import OpenAI
import os
from dotenv import load_dotenv

# ---------------- LOAD ENV ----------------
load_dotenv()

# ---------------- PAGE ----------------
st.set_page_config(page_title="🚀 Data Pilot", layout="wide")

st.title("🚀 Data Pilot")
st.write("Navigate your data with AI Analyst")

# ---------------- API ----------------
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

# ---------------- SESSION ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []

# ---------------- FILE UPLOAD ----------------
uploaded_file = st.file_uploader("📂 Upload CSV File", type=["csv"])

if uploaded_file is None:
    st.info("Upload CSV file to continue.")
    st.stop()

# ---------------- LOAD DATA ----------------
try:
    df = pd.read_csv(uploaded_file)
except Exception as e:
    st.error(e)
    st.stop()

st.subheader("📊 Data Preview")
st.dataframe(df.head())

st.divider()
st.subheader("💬 Ask Questions")

# ---------------- CHAT HISTORY ----------------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ---------------- HELPERS ----------------
def wants_chart(text):
    words = ["chart", "graph", "plot", "trend", "visualize"]
    text = text.lower()
    return any(w in text for w in words)

# ---------------- LLM CODE GEN ----------------
def generate_code(question, columns):

    prompt = f"""
You are an expert AI Data Analyst.

DataFrame name = df

Columns:
{columns}

Convert user question into pandas python code.

SMART RULES:
1. BEST / TOP / HIGHEST -> ranking summary
2. WORST / LOWEST -> lowest result
3. TOTAL -> sum()
4. AVERAGE -> mean()
5. TREND -> group by date/month/year
6. COMPARE -> grouped comparison
7. Never raw rows unless asked

STRICT RULES:
- No explanation
- No markdown
- No print()
- No return
- No matplotlib
- No .plot()
- Final line must be dataframe / series / value

User:
{question}
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    code = response.choices[0].message.content.strip()
    code = code.replace("```python", "").replace("```", "").strip()

    return code

# ---------------- FIX CODE ----------------
def fix_code(old_code, err, columns):

    prompt = f"""
Fix this pandas code.

Columns:
{columns}

Code:
{old_code}

Error:
{err}

Rules:
- No explanation
- No markdown
- No print()
- No return
- No plot()
- Only corrected python code
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    code = response.choices[0].message.content.strip()
    code = code.replace("```python", "").replace("```", "").strip()

    return code

# ---------------- EXECUTE ----------------
def clean_line(x):
    x = x.strip()

    if x.startswith("return "):
        x = x.replace("return ", "", 1)

    return x


def run_code(code):

    local_vars = {"df": df.copy(), "pd": pd}

    lines = [i for i in code.split("\n") if i.strip() != ""]

    # Single line
    if len(lines) == 1:

        line = clean_line(lines[0])

        try:
            return eval(line, {}, local_vars)

        except:
            exec(line, {}, local_vars)
            return None

    # Multi-line
    body = "\n".join(lines[:-1])
    last = clean_line(lines[-1])

    exec(body, {}, local_vars)

    try:
        return eval(last, {}, local_vars)

    except:
        exec(last, {}, local_vars)

        if last in local_vars:
            return local_vars[last]

        return None

# ---------------- CHART ----------------
def show_chart(result):

    st.subheader("📈 Visualization")

    try:
        if isinstance(result, pd.Series):
            st.bar_chart(result)

        elif isinstance(result, pd.DataFrame):

            if result.shape[1] >= 2:

                first_col = result.columns[0]
                chart_df = result.set_index(first_col)

                numeric_cols = chart_df.select_dtypes(include="number")

                if len(numeric_cols.columns) > 0:
                    st.bar_chart(chart_df)

            else:
                st.line_chart(result)

    except Exception as e:
        st.warning(f"Chart Error: {e}")

# ---------------- USER INPUT ----------------
user_input = st.chat_input("Ask about dataset...")

if user_input:

    st.session_state.messages.append({
        "role": "user",
        "content": user_input
    })

    with st.chat_message("user"):
        st.markdown(user_input)

    code = generate_code(user_input, df.columns.tolist())

    try:
        result = run_code(code)

    except Exception as e:

        code = fix_code(code, str(e), df.columns.tolist())
        result = run_code(code)

        st.warning("⚠️ Code auto-corrected")

    with st.chat_message("assistant"):

        st.subheader("🧠 Generated Code")
        st.code(code, language="python")

        st.subheader("📊 Result")

        if isinstance(result, pd.DataFrame):
            st.dataframe(result)

        elif isinstance(result, pd.Series):
            st.dataframe(result)

        else:
            st.write(result)

        if wants_chart(user_input):
            show_chart(result)

    st.session_state.messages.append({
        "role": "assistant",
        "content": "Done"
    })