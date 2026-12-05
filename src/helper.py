from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import TokenTextSplitter
from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate
from langchain_classic.chains.summarize import load_summarize_chain
from langchain_classic.chains import RetrievalQA
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import FAISS
import logging
import os
from pathlib import Path
from typing import Callable, Optional
from dotenv import load_dotenv
from src.prompt import *
from src.question_parser import parse_questions

load_dotenv()
ssl_cert_file = os.getenv("SSL_CERT_FILE")
if ssl_cert_file and not Path(ssl_cert_file).is_file():
    logging.getLogger(__name__).warning(
        "Ignoring SSL_CERT_FILE because the configured certificate file does not exist."
    )
    os.environ.pop("SSL_CERT_FILE", None)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if GROQ_API_KEY:
    os.environ["GROQ_API_KEY"] = GROQ_API_KEY


def file_processing(file_path: str, on_stage: Optional[Callable[[str], None]] = None):
    loader=PyPDFLoader(file_path)
    data=loader.load()
    question_gen=""
    for page in data:
        question_gen+=page.page_content
    if on_stage:
        on_stage("chunking")
    splitter_ques_gen=TokenTextSplitter(
        model_name="gpt-3.5-turbo",
        chunk_size=10000,
        chunk_overlap=200
    )
    chunk_ques_gen=splitter_ques_gen.split_text(question_gen)
    documents_ques_gen=[Document(page_content=chunk) for chunk in chunk_ques_gen]
    splitter_ans_gen=TokenTextSplitter(
        model_name="gpt-3.5-turbo",
        chunk_size=1000,
        chunk_overlap=100
    )
    document_answer_gen=splitter_ans_gen.split_documents(
    documents_ques_gen
    )
    return documents_ques_gen,document_answer_gen


def llm_pipeline(file_path: str, on_stage: Optional[Callable[[str], None]] = None):
    documents_ques_gen,document_answer_gen=file_processing(file_path, on_stage)
    if on_stage:
        on_stage("generating_questions")

    llm_ques_gen_pipeline=ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0.3
    )

    PROMPT = PromptTemplate(
        template=prompt_template,
        input_variables=["text" ]
    )

    REFINE_PROMPT = PromptTemplate(
        template=refine_template,
        input_variables=["text", "existing_answer"]
    )

    ques_gen_chain=load_summarize_chain(llm=llm_ques_gen_pipeline,
                                            chain_type="refine",
                                            verbose=True,
                                            question_prompt=PROMPT,
                                            refine_prompt=REFINE_PROMPT
    )
    que=ques_gen_chain.run(documents_ques_gen)
    filtered_ques_list = parse_questions(que)
    if not filtered_ques_list:
        raise ValueError("The question generator returned no parseable questions.")

    if on_stage:
        on_stage("building_vector_store")
    embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-001"
    )

    # Creates your FAISS index via Google's cloud API (zero local downloads)
    vector_store = FAISS.from_documents(document_answer_gen, embeddings)

    if on_stage:
        on_stage("generating_answers")
    llm_answer_gen=ChatGroq(temperature=0.3, model="openai/gpt-oss-120b")
    answer_generation_chain=RetrievalQA.from_chain_type(
        llm=llm_answer_gen,
        chain_type="stuff",
        retriever=vector_store.as_retriever(),
    )
    return answer_generation_chain,filtered_ques_list