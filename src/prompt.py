from langchain_core.prompts import PromptTemplate

prompt_template = """
You are an expert technical interviewer and educator creating a comprehensive interview question bank for software engineers and programmers.
Your goal is to generate high-quality, conceptually deep, and practical interview questions based on the text below:

------------
{text}
------------

Formatting Rules (STRICT):
1. Group the generated questions logically by topic using numbered headers (e.g., ## 1️⃣ Topic Name, ## 2️⃣ Topic Name).
2. Under each topic, present the questions inside a clean Markdown table with three columns: `| # | Type | Question |`.
3. Include a balanced mix of these exact question types across the topics:
   - **MC** (Multiple-Choice with options **A.**, **B.**, **C.**, **D.**)
   - **T/F** (True/False statement)
   - **SA** (Short-Answer conceptual question)
   - **FIB** (Fill-in-the-Blank using **_____**)
   - **CODE** (Coding-Implementation task in Python, Bash, SQL, or C)
4. Number each item sequentially with its type tag (e.g., **1‑MC**, **2‑T/F**, **3‑SA**, **4‑FIB**, **5‑CODE**).
5. Output ONLY the formatted question bank without introductory chatter.

QUESTIONS:
"""

PROMPT_QUESTIONS = PromptTemplate(
    template=prompt_template,
    input_variables=["text"]
)

refine_template = """
You are an expert technical interviewer creating a structured interview question bank.
We have an existing question bank up to a certain point:

{existing_answer}

We have additional context below to refine or expand the question bank:
------------
{text}
------------

Given the new context, refine the existing question bank by adding new topic sections or appending relevant questions while strictly maintaining the exact Markdown structure:
- Numbered topic headers (`## 1️⃣ Topic Name`)
- Markdown tables (`| # | Type | Question |`)
- Sequential IDs with type tags (**1‑MC**, **2‑T/F**, **3‑SA**, **4‑FIB**, **5‑CODE**)
- A balanced mix of Multiple-Choice, True/False, Short-Answer, Fill-in-the-Blank, and Coding-Implementation questions.

If the new context does not add useful concepts, return the original question bank unchanged.

REFINED QUESTIONS:
"""

REFINE_PROMPT_QUESTIONS = PromptTemplate(
    input_variables=["existing_answer", "text"],
    template=refine_template,
)