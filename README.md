# AI Document RAG Chatbot

An AI-powered document chatbot built using Retrieval-Augmented Generation (RAG).  
Upload PDFs, DOCX files, or website URLs and chat with your documents using a ChatGPT-style interface.

The system retrieves relevant document sections and generates grounded answers with source citations.

---

## Features

• Upload PDF and DOCX documents  
• Import web pages via URL  
• Chat with documents using natural language  
• Source citations for answers  
• ChatGPT-style interface  
• Vector search using FAISS  
• Configurable AI provider layer

AI provider can be changed via configuration:

• Local LLM support via Ollama  
• Embeddings using Sentence Transformers  
• Can be adapted to other AI providers through configuration

---

## Example Use Cases

This project can be used to build:

• AI document chatbots  
• Customer support knowledge assistants  
• Internal company knowledge search tools  
• Website content Q&A systems  
• AI research assistants

---

## Tech Stack

Frontend

Next.js  
React  
TypeScript  

Backend

FastAPI  
Python  

AI Stack

Sentence Transformers (embeddings)  
FAISS (vector database)  
Ollama (local LLM)

---

## Architecture

User  
↓  
Next.js Frontend  
↓  
FastAPI Backend  
↓  
Document Parser  
↓  
Text Chunking  
↓  
Embeddings (Sentence Transformers)  
↓  
FAISS Vector Search  
↓  
LLM (Ollama or other provider)  
↓  
Answer with sources

---

## Screenshots

Example:

### Chat Interface
![Chat UI](screenshots/dashboard.png)

### URL As Source
![Source URL](screenshots/source-from-url.png)

### Generating Answer From Url Source
![Answer Source URL](screenshots/answer-from-url.png)

### PDF As Source
![Source PDF](screenshots/source-from-pdf.png)

### Uploaded pdf into knowledge Base
![PDF uploaded](screenshots/new-document-upload.png)

### Asking question which can be answered from the document
![Question Source PDF](screenshots/question-from-document.png)


### Generating Answer with source as pdf document
![Answer Source PDF](screenshots/answer-from-document.png)
---

## Installation

### 1. Clone the repository

git clone https://github.com/FahadAshraf29/ai-document-rag-chatbot.git  
cd ai-document-rag-chatbot

---

### 2. Backend Setup

cd backend  
pip install -r requirements.txt  

Run the server:

python -m uvicorn app.main:app --reload

Backend runs at:

http://127.0.0.1:8000

---

### 3. Frontend Setup

cd frontend  
npm install  
npm run dev

Frontend runs at:

http://localhost:3000

---

## Configuration

The AI layer is configurable through environment variables.

Example `.env`:

LLM_PROVIDER=ollama  
EMBEDDING_PROVIDER=sentence_transformers  

OLLAMA_BASE_URL=http://localhost:11434  
OLLAMA_LLM_MODEL=llama3.1:8b  

SENTENCE_TRANSFORMER_MODEL=all-MiniLM-L6-v2

This allows the system to switch between AI providers without changing application code.

---

## Example Questions

After uploading documents, you can ask questions such as:

What is the vacation policy?  
Summarize this document.  
What security features does BigCommerce provide?  
Explain the pricing model.

The assistant retrieves relevant chunks and generates a grounded response.

---

## Future Improvements

• Streaming responses  
• Multi-user workspaces  
• Support for additional LLM providers  
• PostgreSQL + pgvector support  
• Cloud deployment

---

## License

MIT License

---

## Author

Developed as a full-stack AI RAG chatbot project demonstrating:

• AI application architecture  
• vector search systems  
• LLM integration  
• full-stack development

---

## Keywords

RAG • AI Chatbot • FastAPI • Next.js • Ollama • FAISS • Document AI • LLM Applications