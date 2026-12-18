
import streamlit as st
import chromadb
from groq import Groq
from pypdf import PdfReader
from io import BytesIO
import hashlib


# ==========================================
# 1. GROQ API KEY - PASTE YOUR KEY HERE
# ==========================================

GROQ_API_KEY = st.secrets["GROQ_API_KEY"]

# ==========================================
# 2. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Chat with your PDF",
    page_icon="📄",
    layout="centered"
)


# ==========================================
# 3. CUSTOM CSS
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #F7F8F6;
    font-family: Arial, sans-serif;
}

.block-container {
    max-width: 850px;
    padding-top: 2rem;
    padding-bottom: 2rem;
}

/* Main heading */

.title {
    text-align: center;
    font-size: 36px;
    font-weight: 800;
    color: #172B27;
    margin-bottom: 5px;
}

.subtitle {
    text-align: center;
    color: #777777;
    font-size: 14px;
    line-height: 1.6;
    margin-bottom: 30px;
}

/* Section heading */

.section-label {
    font-size: 14px;
    font-weight: 700;
    color: #34423D;
    margin-bottom: 10px;
}

/* Upload box */

[data-testid="stFileUploader"] {
    background: white;
    border: 1px solid #DDE5E0;
    border-radius: 13px;
    padding: 12px;
}

/* Statistics cards */

.stat-card {
    background: #FFFFFF;
    border: 1px solid #E9EDE9;
    border-radius: 12px;
    padding: 14px;
    min-height: 75px;
}

.stat-number {
    font-size: 22px;
    font-weight: 800;
    color: #26352F;
}

.stat-label {
    font-size: 12px;
    color: #777777;
}

/* Welcome message */

.welcome {
    background: #FFFFFF;
    border: 1px solid #E4EAE5;
    border-radius: 14px;
    padding: 22px;
    text-align: center;
    color: #69736D;
    margin-top: 20px;
    font-size: 14px;
}

/* Expander */

div[data-testid="stExpander"] {
    background: white;
    border: 1px solid #E5EAE6;
    border-radius: 12px;
}

/* Chat message */

[data-testid="stChatMessage"] {
    background: white;
    border: 1px solid #E8ECE9;
    border-radius: 14px;
    padding: 15px;
}
/* Chat answer text color */

[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"],
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {

    color: #1F2937 !important;

    font-size: 16px;

    line-height: 1.7;

}

/* Chat input */

[data-testid="stChatInput"] {
    border: 1px solid #A8CBB8;
    border-radius: 14px;
}

/* Footer */

.footer {
    text-align: center;
    color: #929A94;
    font-size: 12px;
    margin-top: 30px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 4. INITIALIZE SESSION STATE
# ==========================================

if "client" not in st.session_state:
    st.session_state.client = chromadb.Client()

if "collection" not in st.session_state:
    st.session_state.collection = None

if "messages" not in st.session_state:
    st.session_state.messages = []

if "file_hash" not in st.session_state:
    st.session_state.file_hash = None

if "pdf_data" not in st.session_state:
    st.session_state.pdf_data = None


# ==========================================
# 5. HEADER
# ==========================================

st.markdown(
    '<div class="title">Chat with your PDF</div>',
    unsafe_allow_html=True
)

st.markdown("""
<div class="subtitle">
Upload a PDF and ask as many questions as you like.
Answers come only from your document.
If it isn't there, the AI will say so.
</div>
""", unsafe_allow_html=True)


# ==========================================
# 6. PDF UPLOAD
# ==========================================

st.markdown(
    '<div class="section-label">📄 Upload your PDF</div>',
    unsafe_allow_html=True
)

uploaded_file = st.file_uploader(
    "Choose your PDF",
    type=["pdf"],
    label_visibility="collapsed"
)


# ==========================================
# 7. CHUNKING FUNCTION
# ==========================================

def create_chunks(text, page_number):

    chunk_size = 1000
    overlap = 150

    chunks = []

    start = 0

    while start < len(text):

        end = start + chunk_size

        content = text[start:end].strip()

        if content:

            chunks.append({
                "text": content,
                "page": page_number
            })

        start += chunk_size - overlap

    return chunks


# ==========================================
# 8. PROCESS PDF
# ==========================================

if uploaded_file is not None:

    pdf_bytes = uploaded_file.getvalue()

    current_hash = hashlib.sha256(
        pdf_bytes
    ).hexdigest()

    if current_hash != st.session_state.file_hash:

        try:

            with st.spinner("Reading your PDF..."):

                reader = PdfReader(BytesIO(pdf_bytes))

                all_chunks = []
                full_text = ""

                for page_number, page in enumerate(
                    reader.pages, start=1
                ):

                    page_text = page.extract_text() or ""

                    full_text += page_text + "\n"

                    all_chunks.extend(
                        create_chunks(page_text, page_number)
                    )

                if not all_chunks:

                    st.error(
                        "No readable text found in this PDF. "
                        "Scanned PDFs require OCR."
                    )

                    st.stop()

                # Create unique collection

                collection_name = "pdf_" + current_hash[:20]

                collection = (
                    st.session_state.client
                    .get_or_create_collection(
                        name=collection_name
                    )
                )

                documents = [
                    chunk["text"] for chunk in all_chunks
                ]

                metadatas = [
                    {"page": chunk["page"]}
                    for chunk in all_chunks
                ]

                ids = [
                    f"chunk_{i}"
                    for i in range(len(all_chunks))
                ]

                if collection.count() == 0:

                    collection.add(
                        documents=documents,
                        metadatas=metadatas,
                        ids=ids
                    )

                st.session_state.collection = collection
                st.session_state.file_hash = current_hash

                st.session_state.pdf_data = {
                    "name": uploaded_file.name,
                    "pages": len(reader.pages),
                    "characters": len(full_text),
                    "chunks": len(all_chunks)
                }

                st.session_state.messages = []

        except Exception as e:

            st.error(f"PDF Error: {e}")
            st.stop()


# ==========================================
# 9. DOCUMENT STATISTICS
# ==========================================

if st.session_state.pdf_data:

    data = st.session_state.pdf_data

    st.markdown("")

    st.caption("📁 " + data["name"])

    col1, col2, col3, col4 = st.columns(4)

    stats = [
        (data["pages"], "Pages read"),
        (data["characters"], "Characters"),
        (data["chunks"], "Chunks"),
        (st.session_state.collection.count(), "Stored")
    ]

    for col, (number, label) in zip(
        [col1, col2, col3, col4], stats
    ):

        with col:

            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-number">{number:,}</div>
                <div class="stat-label">{label}</div>
            </div>
            """, unsafe_allow_html=True)


    # ======================================
    # 10. PDF PREPARATION DETAILS
    # ======================================

    with st.expander("› How your PDF was prepared"):

        st.write("1. PDF text extracted using PyPDF.")

        st.write("2. Text divided into 1000-character chunks.")

        st.write("3. Each chunk stored in ChromaDB.")

        st.write("4. ChromaDB generates embeddings.")

        st.write("5. Relevant chunks retrieved for your question.")

        st.write("6. Groq generates the final answer.")


# ==========================================
# 11. WELCOME MESSAGE
# ==========================================

if not st.session_state.collection:

    st.markdown("""
    <div class="welcome">
        👋 <b>Welcome to Chat with your PDF!</b>
        <br><br>
        Upload your PDF above to get started.
        <br>
        Ask questions and get answers directly
        from your document.
    </div>
    """, unsafe_allow_html=True)

    st.stop()


# ==========================================
# 12. CHAT HISTORY
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if message.get("pages"):

            st.caption(
                "📖 Pages: " +
                ", ".join(map(str, message["pages"]))
            )


# ==========================================
# 13. CHAT INPUT
# ==========================================

question = st.chat_input(
    "Ask your question about this PDF..."
)


# ==========================================
# 14. RAG + GROQ RESPONSE
# ==========================================

if question:

    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):

        try:

            with st.spinner("Searching your PDF..."):

                # RETRIEVAL

                collection = st.session_state.collection

                results = collection.query(
                    query_texts=[question],
                    n_results=min(4, collection.count()),
                    include=["documents", "metadatas"]
                )

                documents = results["documents"][0]
                metadatas = results["metadatas"][0]

                context = ""
                pages = set()

                for doc, metadata in zip(
                    documents, metadatas
                ):

                    page = metadata["page"]

                    pages.add(page)

                    context += (
                        f"\n[Page {page}]\n{doc}\n"
                    )

                # GROQ CLIENT

                ai = Groq(api_key=GROQ_API_KEY)
                GROQ_API_KEY = st.secrets["GROQ_API_KEY"]

                # PROMPT

                system_prompt = """
You are a helpful PDF question-answering assistant.

IMPORTANT RULES:

1. Answer ONLY using the uploaded PDF context.
2. Never use outside knowledge.
3. Do not invent facts.
4. If the answer is not present in the PDF, say:
   "Sorry, this information is not available in your PDF."
5. Explain answers clearly and simply.
6. Use bullet points when needed.
7. Mention the relevant PDF page numbers.
"""

                user_prompt = f"""
PDF CONTEXT:
{context}

USER QUESTION:
{question}

Answer using only the PDF context.
"""

                # GENERATE ANSWER

                response = ai.chat.completions.create(
                    model="openai/gpt-oss-20b",
                    messages=[
                        {
                            "role": "system",
                            "content": system_prompt
                        },
                        {
                            "role": "user",
                            "content": user_prompt
                        }
                    ],
                    temperature=0.2
                )

                answer = response.choices[0].message.content

                # DISPLAY ANSWER

                st.markdown(answer)

                page_list = sorted(pages)

                st.caption(
                    "📖 Referenced PDF pages: " +
                    ", ".join(map(str, page_list))
                )

                # SAVE HISTORY

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "pages": page_list
                })

        except Exception as e:

            st.error(f"Error: {e}")

            st.session_state.messages.pop()


# ==========================================
# 15. FOOTER
# ==========================================

st.markdown("""
<div class="footer">
    Read → Cut → Store → Search → Ask
    <br><br>
    Built with Python | Streamlit | ChromaDB | Groq
</div>
""", unsafe_allow_html=True)
