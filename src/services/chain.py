from langchain_core.output_parsers import StrOutputParser

from src.infra.llm import get_llm
from src.prompts.rag_prompt import get_rag_prompt


def build_chain():

    llm = get_llm()

    prompt = get_rag_prompt()

    chain = prompt | llm | StrOutputParser()

    return chain