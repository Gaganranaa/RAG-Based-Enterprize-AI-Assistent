# RAG-Based-Enterprize-AI-Assistent
An AI-powered Enterprise Assistant built using Python, Flask, Gemini API, and Retrieval-Augmented Generation (RAG). It enables users to upload PDF documents, ask questions, and receive intelligent, context-aware answers using document-based information. 
# RAG-Based Enterprise AI Assistant

The **RAG-Based Enterprise AI Assistant** is an intelligent document-based question-answering system designed to help organizations efficiently access and retrieve information from their documents. It uses Retrieval-Augmented Generation (RAG) to provide accurate, relevant, and context-aware responses based on uploaded PDF files.

The system integrates Google's Gemini API for AI-powered response generation and Sentence Transformers for semantic text embeddings and similarity-based document retrieval.

### Key Features
- **AI-Powered Question Answering:** Ask questions and receive context-aware answers from uploaded documents.
- **PDF Document Upload:** Upload and process PDF documents for knowledge extraction.
- **Semantic Search:** Retrieve relevant information using vector embeddings.
- **Multimodal Document Understanding:** Support for understanding text and images within PDF documents.
- **User Authentication:** Secure login and registration system.
- **Role-Based Access Control:** Manage user permissions based on roles.
- **Document Management:** Upload, organize, and access documents.
- **Chat History:** Maintain previous conversations.
- **Interactive Dashboard:** User-friendly interface for managing documents and interacting with AI.

### Technologies Used
- Python
- Flask
- HTML5, CSS3, JavaScript
- Google Gemini API
- Sentence Transformers
- NumPy
- SQLite
- PyMuPDF
- PyPDF
- Pillow

### How It Works
1. Users upload PDF documents.
2. The system extracts text and processes document content.
3. Text is divided into smaller chunks.
4. Sentence Transformers generate vector embeddings.
5. Relevant information is retrieved using semantic similarity.
6. Retrieved context is sent to Gemini API.
7. Gemini generates a meaningful, context-aware answer.

### Project Objective
The main objective is to simplify enterprise knowledge management by allowing users to interact with organizational documents through natural language queries instead of manually searching through large files.

### Future Enhancements
- Support for Word, Excel, and PowerPoint files.
- OCR support for scanned documents.
- Advanced hybrid search and reranking.
- Improved document-level access permissions.
- Multilingual question answering.
- Integration with vector databases.
