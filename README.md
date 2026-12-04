# AutoStream AI

**An Agentic AI System for Autonomous Lead Qualification, Customer Interaction, and CRM Automation.**

AutoStream AI automates lead qualification, customer interaction, and CRM data collection using intent-aware workflows, Retrieval-Augmented Generation (RAG), persistent memory, and intelligent tool calling.

---

## Overview

AutoStream AI is an agentic AI application designed to automate customer conversations and lead management for small businesses and content creators.

Unlike traditional chatbots that simply respond to user queries, AutoStream AI understands customer intent, retrieves relevant business information, qualifies potential leads, and automatically stores customer details in a CRM database.

The system uses LangGraph to orchestrate multi-step conversational workflows and maintain state across interactions.

---

## Problem

Small businesses and content creators frequently lose potential customers because:

- Initial inquiries are not handled consistently.
- Lead information is collected manually.
- Customer intent is difficult to qualify at scale.
- Repetitive queries consume significant time.

Traditional chatbots answer questions but rarely take meaningful actions.

## Solution

AutoStream AI combines intent detection, Retrieval-Augmented Generation (RAG), persistent memory, and tool calling to create an autonomous lead management workflow.

Instead of simply responding to users, the agent:

1. Understands user intent.
2. Retrieves relevant business information.
3. Qualifies potential leads.
4. Collects customer details.
5. Stores lead information in a CRM database.

---

## System Architecture

```text
                  User Message
                       │
                       ▼
                Intent Classifier
                       │
          ┌────────────┼──────────────┐
          ▼            ▼              ▼
       Greeting     Inquiry      Lead Collection
          │            │              │
          └────────────┼──────────────┘
                       │
                       ▼
                RAG Retrieval Engine
                       │
                       ▼
                Response Generation
                       │
                       ▼
                CRM Database Update
                       │
                       ▼
                Dashboard & Analytics
```

---

## Key Features

### 1. Intent-Aware Routing

The system classifies user messages into different categories:

- Greeting
- Product Inquiry
- Lead Collection

Based on the detected intent, the conversation is routed through the appropriate workflow.

### 2. Retrieval-Augmented Generation (RAG)

- Retrieves business information from a knowledge base.
- Generates context-aware responses.
- Reduces dependence on LLM internal knowledge.
- Provides business-specific answers.

### 3. Automated Lead Qualification

- Identifies high-intent users.
- Initiates structured lead collection.
- Collects customer information.
- Stores qualified leads in the CRM database.

### 4. Persistent Memory

- Preserves conversation state across sessions.
- Maintains previously collected information.
- Uses database-backed checkpoints.
- Supports multi-step conversations.

### 5. Authentication System

- Secure user registration.
- JWT-based authentication.
- Protected application access.

### 6. CRM Integration

- Automatically stores lead information.
- Maintains customer records.
- Supports further sales engagement.

---

## Engineering Challenges

### 1. Multi-Step Lead Collection

**Challenge**

The AI needed to remember previously collected information while gathering additional lead details.

**Solution**

Implemented state management using LangGraph state transitions and persistent storage.

**Result**

The workflow remains consistent across long conversations.

### 2. Reducing Hallucinations

**Challenge**

Product pricing and policy information needed to remain factually accurate.

**Solution**

Integrated a retrieval layer using knowledge-base-driven responses.

**Result**

Improved response grounding and reduced hallucinations.

### 3. Conversation Persistence

**Challenge**

Users expect conversations to continue after re-login.

**Solution**

Implemented chat state persistence at the database layer.

**Result**

Historical conversation context remains available across sessions.

---

## Design Decisions

### Why LangGraph?

The application requires deterministic workflows and state transitions rather than a simple prompt-response loop.

LangGraph provides:

- Stateful workflow orchestration.
- Conditional routing.
- Multi-step agent execution.
- Persistent conversation management.

### Why RAG?

Business data changes frequently and should not be hardcoded into prompts.

RAG allows the system to retrieve relevant information from an external knowledge base before generating responses.

### Why SQLite?

SQLite provides a lightweight and portable solution for development and small-scale deployments.

It simplifies database management without requiring a separate database server.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| AI Framework | LangGraph, LangChain |
| Knowledge Retrieval | ChromaDB / FAISS |
| Database | SQLite |
| Authentication | JWT |
| LLM | Google Gemini |

---

## Repository Structure

```text
AutoStream-AI/
│
├── agent.py
├── rag.py
├── app.py
├── auth.py
├── database.py
├── tools.py
│
├── knowledge_base.json
├── users.json
├── leads.json
│
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Clone Repository

```bash
git clone https://github.com/NikitaDevda/AutoStream-AI.git

cd AutoStream-AI
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root.

```env
GOOGLE_API_KEY=your_api_key
```

### 4. Run the Application

```bash
python app.py
```

---

## Demo

### 1. Product Inquiry

**User:**

```text
What are your pricing plans?
```

**Agent:**

```text
Retrieves pricing information from the knowledge base
and generates a grounded response.
```

### 2. Lead Collection

**User:**

```text
I want to purchase your service.
```

**Agent:**

```text
Identifies purchase intent, collects customer details,
and stores the lead in the CRM database.
```

---

## Future Work

- Multi-agent lead qualification.
- CRM integrations (HubSpot, Salesforce).
- WhatsApp integration.
- AI-powered lead scoring models.
- Advanced analytics dashboard.
- Human-in-the-loop review workflows.


