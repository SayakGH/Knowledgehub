from src.services.retriever import RetrievalService
from src.services.chain import build_chain
from src.memory.rag_memory import add_memory_to_rag_chain


class RAGService:

    def __init__(self):

        self.retriever = RetrievalService()

        self.chain = add_memory_to_rag_chain(
            build_chain()
        )

    async def query(
        self,
        session_id: str,
        question: str,
        top_k: int = 5
    ) -> str:

        # Retrieve relevant documents

        documents = await self.retriever.retrieve(
            query=question,
            top_k=top_k
        )

        # Combine retrieved chunks

        context = "\n\n".join(
            doc.page_content for doc in documents
        )

        if not context.strip():
            context = "No relevant documents were retrieved."

        # Generate answer with conversational memory

        answer = await self.chain.ainvoke(
            {
                "question": question,
                "context": context
            },
            config={
                "configurable": {
                    "session_id": str(session_id)
                }
            }
        )

        return answer