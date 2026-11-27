import llm
from rag import load_docs, make_chunks, Search

docs = load_docs("docs")
chunks = make_chunks(docs)
print(f"{len(docs)} documents -> {len(chunks)} chunks")
search = Search(chunks)

for question in ["How many days of annual leave do I get?",
                 "What is the hotel limit per night?",
                 "What is the company's health insurance coverage?"]:
    hits = search.find(question, k=2)
    context = "\n\n".join(f"[{h['doc']}]\n{h['text']}" for h in hits)
    answer = llm.chat(
        f"CONTEXT:\n{context}\n\nQUESTION: {question}",
        system="Answer ONLY from the context. Cite the document name. "
               "If the context does not contain the answer, say: I don't have that information.",
    )
    print("\nQ:", question)
    print("Found in:", [h["doc"] for h in hits])
    print("A:", answer)