
# Graph-Augmented Repository Intelligence for Efficient Context Retrieval in Large Language Models

## 1. Vision

Build an AI system that allows developers to chat with large code repositories while minimizing token usage and preserving answer quality.

Core hypothesis:

> Dependency-aware retrieval combined with semantic search and context compression can reduce token usage while maintaining repository understanding.

---

# 2. Problem

Current repository-chat systems rely heavily on:

- Keyword search
- Vector similarity
- Naive RAG
- Entire-file retrieval

Problems:

- High API cost
- Slow responses
- Hallucinations
- Context window limitations
- Irrelevant files in prompts

---

# 3. Our Exact Idea

Instead of sending entire files to the LLM, we will:

1. Parse the repository.
2. Build dependency graphs.
3. Generate embeddings.
4. Rank files.
5. Compress the context.
6. Send only the most relevant snippets.

Pipeline:

User Query
→ Semantic Retrieval
→ Dependency Expansion
→ File Ranking
→ Context Compression
→ LLM
→ Answer

---

# 4. Architecture

## Module 1: Repository Parser

Input:

- GitHub repository
- Local repository

Extract:

- Classes
- Functions
- Imports
- Interfaces
- Modules

Tools:

- Tree-sitter
- AST parser

---

## Module 2: Dependency Graph

Graph representation:

Node = File

Edge = Import / Function Call / Inheritance

Example:

login_screen.dart
↓
auth_service.dart
↓
database.dart

---

## Module 3: Embedding Engine

Convert:

- Functions
- Classes
- Files

into vectors.

Models:

- CodeBERT
- GraphCodeBERT
- UniXcoder

Vector DB:

- FAISS

---

## Module 4: Semantic Retrieval

Input:

"Why is authentication failing?"

Retrieve top-k candidates using embeddings.

---

## Module 5: Dependency Expansion

Expand retrieval results using:

- Imports
- Call graph
- Class hierarchy
- Dependency distance

---

## Module 6: Learning-based Ranking

Features:

- Semantic similarity
- Dependency score
- Git activity
- File centrality
- Function call frequency

Model options:

- XGBoost
- LightGBM
- Neural ranker

Output:

Relevance score.

---

## Module 7: Context Compression

Compress:

- Entire file → relevant functions
- Entire class → relevant methods

Compression techniques:

- AST pruning
- Snippet extraction
- LLM summarization

---

# 5. Research Questions

RQ1:

Can dependency-aware retrieval reduce token usage?

RQ2:

Can context compression maintain answer quality?

RQ3:

Can graph information outperform semantic retrieval?

---

# 6. Dataset

Sources:

- Flutter Gallery
- Awesome Flutter
- Android samples
- Spring Boot repositories
- React repositories

Repository size:

- 50–200 repositories

Questions:

- Where is login implemented?
- Why is payment failing?
- Where is API initialization done?

---

# 7. Evaluation Metrics

## Retrieval Metrics

- Precision@k
- Recall@k
- MRR

## Efficiency Metrics

- Token reduction
- Latency
- API cost

## Quality Metrics

- Accuracy
- Human evaluation

---

# 8. Technology Stack

Backend:

- Python
- FastAPI

ML:

- PyTorch
- Hugging Face
- Scikit-learn

Database:

- PostgreSQL

Vector database:

- FAISS

Frontend:

- Flutter / React

Deployment:

- Docker

---

# 9. Team Division

Member 1:

Parser + AST

Member 2:

Graph generation

Member 3:

ML ranking + retrieval

Member 4:

Frontend + evaluation

---

# 10. Future Scope

- Multi-language support
- Reinforcement learning
- IDE integration
- VS Code extension
- Real-time repository indexing
