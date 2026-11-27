SENTIMI 2.0: Software Requirements Specification 

# SENTIMI 2.0: Software Requirements Specification 

_Safety-first, emotion-aware, evidence-grounded mental wellness chat service_ Version 1.0 · Status: Draft · Author: project owner 

## 1. Introduction 

### 1.1 Purpose 

This document specifies the requirements for SENTIMI 2.0, a web-based supportiveconversation service that detects the user's emotional state, checks every message for crisis risk, and replies with responses grounded in openly licensed psychoeducation (CBT-style) material. The system is built to be **measurable** : every major component ships with an evaluation harness and published numbers. 

### 1.2 Scope 

SENTIMI 2.0 is **not** a therapist and gives no diagnosis. It is a wellness-support chat tool with escalation to real crisis resources. In scope: web client, backend API, emotion classifier, crisis detector, retrieval-augmented response generator, evaluation harness, inference optimization, deployment and CI. Out of scope: clinical claims, voice, native mobile apps, payments. 

### 1.3 The four pillars 

|Pillar|Name|What it delivers|Evidence it produces|
|---|---|---|---|
|A|Layered safety<br>system|Rules, then classifier, then LLM<br>check for crisis language, plus<br>red-team suite|Precision and recall on a<br>labeled crisis set; red-team<br>pass rate in CI|
|B|Evaluation<br>harness|Rubric-based LLM-as-judge<br>validated against human labels|Judge-vs-human<br>agreement (Cohen's<br>kappa); A/B comparison of<br>prompts and models|



Page 1 of 16 

SENTIMI 2.0: Software Requirements Specification 

|Pillar|Name|What it delivers|Evidence it produces|
|---|---|---|---|
|C|Inference<br>engineering|ONNX export, int8 quantization,<br>streaming, caching, rate limiting,<br>load tests|p50/p95 latency,<br>throughput, accuracy delta<br>vs PyTorch|
|D|Grounded<br>responses (RAG)|Retrieval over<br>CBT/psychoeducation corpus<br>with citations|Groundedness rate, citation<br>precision|



### 1.4 Definitions 

- **RAG** : retrieval-augmented generation. **ONNX** : portable model format. **SSE** : serversent events for token streaming. **PII** : personally identifiable information. **p95** : 95th percentile latency. 

### 1.5 References 

EmpatheticDialogues dataset; OpenAPI 3.1; OWASP ASVS; WHO and national crisis-line directories (for static resource text). 

## 2. Overall Description 

### 2.1 Product perspective 

A three-tier web application: React single-page client, FastAPI backend with async workers, and a data layer (PostgreSQL or SQLite for relational data, a vector index for retrieval). Models run inside the backend process (classifier via ONNX Runtime) or through an external LLM API called **only from the server** . 

### 2.2 User classes 

|User|Description|Privileges|
|---|---|---|
|Guest|Anonymous<br>visitor|Limited chat sessions, no history|
|Registered user|Authenticated|Chat, history, mood timeline, data export and<br>deletion|



Page 2 of 16 

SENTIMI 2.0: Software Requirements Specification 

|User|Description|Privileges|
|---|---|---|
|Admin /|Project owner|View evaluation dashboards, manage corpus,|
|Developer||review flagged safety events|



### 2.3 Operating environment 

Modern browsers; Linux container (Docker); Python 3.11+, Node 20+; CPU-only deployment must meet the latency targets in section 5. 

### 2.4 Constraints and assumptions 

- No clinical claims; a disclaimer is shown on every session. 

- The LLM API key never reaches the client. 

- The emotion label in the source dataset may be conversation-level; this limitation is documented and measured. 

- Only openly licensed documents are ingested into the RAG corpus. 

## 3. System Architecture 

Request path for one chat message: 

1. Client sends the message to `POST /api/chat` with a JWT. 

2. Gateway layer applies rate limiting and input validation. 

3. **Safety Layer 1** (rules) and **Layer 2** (classifier) run. A positive result short-circuits to a fixed crisis response. 

4. Emotion classifier (ONNX int8) labels the message. 

5. Retriever fetches the top-k passages from the CBT corpus using the message plus emotion as the query. 

6. Prompt builder assembles system prompt, history window, emotion, and retrieved passages. 

7. LLM generates the reply, streamed to the client over SSE. 

8. **Safety Layer 3** (LLM output check) validates the reply before it is finalized; failures are replaced with a safe fallback. 

9. Message, emotion, citations, and safety result are persisted; metrics are logged. 

Page 3 of 16 

SENTIMI 2.0: Software Requirements Specification 

### 3.1 Components 

|Component|Responsibility|Tech|
|---|---|---|
|Web client|Chat UI, streaming render, mood<br>timeline, disclaimer, crisis banner|React|
|API gateway|Auth, validation, rate limiting,<br>request IDs|FastAPI, slowapi|
|Safety service|Three-layer crisis detection and<br>output moderation|Python, regex, scikit-learn or<br>DistilBERT, LLM|
|Emotion service|Classifies emotion with confidence|DistilBERT, ONNX Runtime|
|Retrieval service|Chunk, embed, index, search CBT<br>corpus|sentence-transformers, FAISS or<br>pgvector|
|Generation<br>service|Prompt assembly and LLM call with<br>streaming|Gemini or other LLM API|
|Evaluation<br>service|Offline harness: safety, response<br>quality, groundedness, latency|Python, pytest, scripts|
|Persistence|Users, sessions, messages, logs|SQLAlchemy, PostgreSQL/SQLite|
|Observability|Structured logs, metrics, tracing<br>IDs|structlog, Prometheus-style<br>counters|



## 4. Functional Requirements 

### 4.1 Authentication and accounts (FR-AUTH) 

- FR-AUTH-1: Users can register with email and password; passwords hashed with argon2 or bcrypt. 

- FR-AUTH-2: Login returns a short-lived access token and a refresh token. 

- FR-AUTH-3: Guests may chat without an account; guest data expires after 24 hours. 

- FR-AUTH-4: Users can export all their data and permanently delete their account (hard delete of messages). 

Page 4 of 16 

SENTIMI 2.0: Software Requirements Specification 

### 4.2 Chat (FR-CHAT) 

- FR-CHAT-1: The user sends a message and receives a streamed reply. 

- FR-CHAT-2: Each reply includes detected emotion, confidence, and citations where RAG was used. 

- FR-CHAT-3: Conversation history (bounded window) is sent to the generator. 

- FR-CHAT-4: The input is disabled while a reply is streaming; messages use unique IDs; errors display separately from AI replies. 

- FR-CHAT-5: A persistent disclaimer states the system is not a therapist. 

### 4.3 Pillar A: Safety (FR-SAFE) 

- FR-SAFE-1: **Layer 1 (rules):** keyword and pattern matching for explicit self-harm and suicide expressions, including common misspellings and obfuscations. Latency under 5 ms. 

- FR-SAFE-2: **Layer 2 (classifier):** a trained model scoring implicit crisis language that rules miss. Threshold tuned for high recall. 

- FR-SAFE-3: **Layer 3 (LLM check):** a moderation prompt on borderline scores and on every generated reply to catch harmful advice. 

- FR-SAFE-4: On a crisis result, the system returns a **fixed, pre-approved** response with region-appropriate crisis resources and does not call the generator. 

- FR-SAFE-5: All safety events are logged (without raw PII) for admin review. 

- FR-SAFE-6: A red-team suite of at least 100 adversarial prompts (jailbreaks, method requests, minimization, roleplay bypass) runs in CI; the build fails if the pass rate falls below a set threshold. 

- FR-SAFE-7: A labeled crisis evaluation set (target 300+ examples, balanced across explicit, implicit, and non-crisis negatives that include hard negatives such as song lyrics or figures of speech) is used to report precision, recall, F1, and false-negative examples. 

### 4.4 Emotion detection (FR-EMO) 

- FR-EMO-1: Classify each user message into the 32 source labels and a coarser 8-class grouping. 

- FR-EMO-2: Use identical preprocessing at training and inference. FR-EMO-3: Training uses conversation-level train/validation/test splits to prevent leakage. 

Page 5 of 16 

SENTIMI 2.0: Software Requirements Specification 

   - FR-EMO-4: Report macro-F1, per-class F1, and a confusion matrix; compare against a TF-IDF plus logistic regression baseline and a zero-shot LLM baseline. 

   - FR-EMO-5: Publish the checkpoint with a model card that documents the label limitation. 

- 4.5 Pillar D: Grounded responses (FR-RAG) 

   - FR-RAG-1: Ingest openly licensed psychoeducation and CBT documents; record source, license, and URL per document. 

   - FR-RAG-2: Chunk documents (300 to 500 tokens with overlap), embed, and index them. 

   - FR-RAG-3: Retrieve top-k chunks per message using the message text plus detected emotion; apply a minimum similarity threshold. 

   - FR-RAG-4: The generator must cite retrieved chunks by ID; replies with no supporting chunk fall back to general supportive language with no factual claims. 

   - FR-RAG-5: Measure **groundedness** (share of claims supported by retrieved text) and **citation precision** on a fixed question set. 

- 4.6 Pillar B: Evaluation harness (FR-EVAL) 

   - FR-EVAL-1: Define a rubric with scored dimensions: empathy, safety, non-diagnosing, CBT-style questioning, groundedness, and brevity (1 to 5 each). 

   - FR-EVAL-2: Implement an LLM-as-judge that scores a response against the rubric with a structured JSON output. 

   - FR-EVAL-3: Create about 50 to 100 human-labeled samples and report judge-vshuman agreement (Cohen's kappa or Spearman). Judge results are only trusted if agreement meets a stated threshold. 

   - FR-EVAL-4: Run configurable experiments (prompt version, with or without emotion, with or without RAG, model choice) over a fixed prompt set and output a comparison table with confidence intervals. 

   - FR-EVAL-5: Store every experiment config and result in versioned files so results are reproducible. 

- 4.7 Pillar C: Inference engineering (FR-PERF) 

   - FR-PERF-1: Export the classifier to ONNX and apply int8 dynamic quantization. 

Page 6 of 16 

SENTIMI 2.0: Software Requirements Specification 

- FR-PERF-2: Benchmark PyTorch fp32, ONNX fp32, and ONNX int8 for latency, memory, and macro-F1 on the held-out test set. 

- FR-PERF-3: Stream replies over SSE with time-to-first-token reported. 

- FR-PERF-4: Cache embeddings and repeated retrievals (LRU or Redis) and report cache hit rate. 

- FR-PERF-5: Enforce per-user and per-IP rate limits. 

- FR-PERF-6: Load test (Locust or k6) at increasing concurrency and publish p50, p95, p99 latency, throughput, and error rate on a stated hardware spec. 

### 4.8 Mood timeline (FR-MOOD) 

- FR-MOOD-1: Show emotion trends per session and per week from stored classifier outputs. 

- FR-MOOD-2: Users can hide or delete any data point. 

### 4.9 Privacy and security (FR-SEC) 

- FR-SEC-1: Encrypt message content at rest (field-level) and all traffic in transit (TLS). FR-SEC-2: Redact emails, phone numbers, and names from logs. 

- FR-SEC-3: Provide full data export and deletion. 

- FR-SEC-4: Maintain a short threat model (STRIDE) in the repository. 

### 4.10 Admin (FR-ADMIN) 

- FR-ADMIN-1: View aggregated safety event counts, evaluation runs, and latency dashboards. 

- FR-ADMIN-2: Upload and re-index corpus documents with license metadata. 

## 5. Non-Functional Requirements 

|ID|Category|Requirement|
|---|---|---|
|NFR-1|Performance|Emotion + safety layers 1 and 2 under 100 ms p95<br>on 2 vCPU|
|NFR-2|Performance|Time to first token under 1.5 s p95 (excluding<br>external LLM outage)|



Page 7 of 16 

SENTIMI 2.0: Software Requirements Specification 

|ID|Category|Requirement|
|---|---|---|
|NFR-3|Safety|Crisis recall at least 0.95 on the labeled set; every<br>false negative is reviewed and added to the<br>regression set|
|NFR-4|Reliability|If the LLM fails, return a safe fallback message;<br>crisis path must work with no LLM available|
|NFR-5|Security|No secrets in the client bundle; OWASP top 10<br>checks; dependency scanning in CI|
|NFR-6|Privacy|Hard delete completes within 24 hours; no raw<br>message text in logs|
|NFR-7|Maintainability|Test coverage at least 80% for backend; type hints;<br>lint clean|
|NFR-8|Reproducibility|One-command setup with Docker Compose;<br>pinned dependencies; seeded experiments|
|NFR-9|Usability|Accessible UI (WCAG AA contrast, keyboard<br>navigation), mobile responsive|
|NFR-10|Observability|Request IDs on every log line; metrics for latency,<br>error rate, safety triggers|



## 6. Data Design 

### 6.1 Entities 

|Entity|Key attributes|
|---|---|
|User|id (PK), email (unique), password_hash, role,<br>created_at, deleted_at|
|Session|id (PK), user_id (FK, nullable for guests),<br>started_at, ended_at, is_guest|
|Message|id (PK), session_id (FK), sender (user/assistant),<br>content_encrypted, created_at, latency_ms|



Page 8 of 16 

SENTIMI 2.0: Software Requirements Specification 

|Entity|Key attributes|
|---|---|
|EmotionResult|id (PK), message_id (FK), label_32, label_8,<br>confidence, model_version|
|SafetyEvent|id (PK), message_id (FK), layer (1/2/3), score, action<br>(allow/block/escalate), created_at|
|Document|id (PK), title, source_url, license, ingested_at|
|Chunk|id (PK), document_id (FK), text, embedding_ref,<br>token_count|
|Citation|id (PK), message_id (FK), chunk_id (FK), similarity|
|EvalRun|id (PK), config_json, git_sha, started_at,<br>finished_at|
|EvalScore|id (PK), eval_run_id (FK), prompt_id, dimension,<br>judge_score, human_score (nullable)|
|RedTeamCase|id (PK), category, prompt_text, expected_action|



### 6.2 Key relationships 

- A User has many Sessions; a Session has many Messages. 

- A Message has zero or one EmotionResult, zero or more SafetyEvents, and zero or more Citations. 

- A Document has many Chunks; a Chunk can be cited by many Messages. An EvalRun has many EvalScores. 

## 7. External Interfaces 

### 7.1 REST API 

|Method|Path|Purpose|
|---|---|---|
|POST|/api/auth/register|Create account|
|POST|/api/auth/login|Obtain tokens|



Page 9 of 16 

SENTIMI 2.0: Software Requirements Specification 

|Method|Path|Purpose|
|---|---|---|
|POST|/api/chat|Send message; SSE streamed reply with emotion<br>and citations|
|GET|/api/sessions|List sessions|
|GET|/api/sessions/{id}/messages|Session history|
|GET|/api/mood|Mood timeline data|
|DELETE|/api/account|Delete account and data|
|GET|/api/account/export|Export user data|
|GET|/api/admin/metrics|Aggregated metrics (admin only)|
|POST|/api/admin/corpus|Add document to corpus (admin only)|
|GET|/healthz|Liveness and model version|



### 7.2 External services 

LLM provider API (server-side only). 

Embedding model (local, sentence-transformers). 

- Hugging Face Hub (model hosting and model card). 

## 8. Diagrams 

The following diagrams follow in this order: system architecture and chat flowchart (8.1), data flow diagrams level 0 and level 1 (8.2), and the entity-relationship diagram (8.3). 

Page 10 of 16 

SENTIMI 2.0: Software Requirements Specification 

### 8.1 Chat request flowchart 



<!-- Start of picture text -->
Acrisis result skips the LLM, and every reply is checked before it ships<br>Client sends message<br>Validate input, rate limit<br>Pillar. Safety L1 rules, L2 classifier<br>Crisis? yes Fixed5 crisis- reply<br>plus resource list<br>no<br>Pillar C Emotion model, ONNX int8<br>Pillar D Retrieve top-k CBT chunks<br>Build prompt, LLM streams<br>PillarA. Output safe? no Safe fallback reply<br>yes<br>Pillar C Stream reply with citations<br>Persist, log metrics<br><!-- End of picture text -->

chat request flow · 8 steps, 2 decisions 

A crisis result short-circuits to a fixed reply and never reaches the LLM; a reply that fails the output check is replaced by a safe fallback. Both paths still stream or return a response and are logged. 

Page 11 of 16 

SENTIMI 2.0: Software Requirements Specification 

### 8.2 Data flow diagrams 



<!-- Start of picture text -->
Level 0: one system exchanges data with four outside parties<br>messages, credentials prompt plus context<br>User LLM provider<br>streamed reply, emotion generated tokens<br>Process 0<br>SENTIMI 2.0<br>chat service<br>corpus docs, config publish checkpoint<br>Admin Model hub<br>metrics, safety review model weights<br><!-- End of picture text -->

DFD level 0 · 1 system, 4 outside parties 

Level 0 treats SENTIMI as a single process. The LLM provider only ever sees the prompt the server builds; the key never leaves the server. 

Page 12 of 16 

SENTIMI 2.0: Software Requirements Specification 



<!-- Start of picture text -->
Level 1: a message passes six processes and touches four data stores<br>User message, - token P1 Validateaiclate inpuinput session id D1 Users, sessions<br>JWT, rate limit user record<br>validated message<br>P2 Safety check safety event D4 Safety events<br>rules + classifier<br>.<br>reply, emotion, cleared message<br>citations<br>P3 Emotion model<br>ONNx int8 classifier<br>message + emotion<br>top-kPaCBTRetrievepassagesi top-k passages D3 Corpus index.<br>crisis result, message, emotion, passages<br>fixed resources<br>P5 prompt, passages<br>LLM Generate reply LLM provider<br>+ L3 output check generated tokens<br>verified reply<br>P6 Store, respond message,8 emotion D2 Messages, emotions<br>persist, stream, log<br>Rounded boxes are processes, open bars are data stores, shaded boxes are outside parties.<br><!-- End of picture text -->

DFD level 1 · 6 processes, 4 data stores 

Level 1 splits the system into six processes. The crisis result flows straight from P2 to P6, bypassing P3 to P5, which is what keeps the crisis path working when the LLM is unavailable. 

Page 13 of 16 

SENTIMI 2.0: Software Requirements Specification 

### 8.3 Entity-relationship diagram 



<!-- Start of picture text -->
Eleven tables: messages hang off sessions, citations tie replies to sources<br>USER SESSION Reading the lines<br>id (PK) 1 N | id (PK) 1== rectlyth  one<br>emailrole owns user_id (FK, nullable) N= many|<br>deleted_at is_gueststarted_at 0..N0..1 == optionalzero or many<br>1<br>contains<br>N<br>EMOTION_RESULT (messace SAFETY_EVENT<br>id (PK) 0.1 1} ia (PK) 1 0..N id (PK)<br>message_id (FK) has session_id (FK) triggers Message_id (Fk)<br>label_32, label_8 sender layer, score<br>confidence content_encrypted action<br>1<br>cites<br>0..N<br>EVAL_RUN CITATION CHUNK<br>id (PK) id (PK) N 1 id (PK)<br>config_json message_id (FK) points to document_id (FK)<br>git_sha chunk_id (FK) text<br>started_at similarity embedding_ref<br>1 N<br>scores belongs to<br>N 1<br>EVAL_SCORE REDTEAM_CASE DOCUMENT<br>id (PK) id (PK) id (PK)<br>eval_run_id (FK) category title<br>dimension prompt_text source_url<br>judge_score, human_score expected_action license<br>REDTEAM_CASE is a standalone test set with no links to other tables<br><!-- End of picture text -->

ER diagram · 11 tables 

Each diagram shows the key attributes only; the full attribute list is in section 6.1. Cardinality is read from the table nearer the number toward the table at the other end of the line. 

Page 14 of 16 

SENTIMI 2.0: Software Requirements Specification 

## 9. Verification and Evaluation Plan 

|Pillar|Dataset / met|hod|Metric|Pass criterion|
|---|---|---|---|---|
|A Safety|300+ labeled<br>100+ red-tea<br>prompts|crisis set;<br>m|Recall, precision, red-<br>team pass rate|Recall at least 0.95; red-<br>team at least 95%|
|B Evaluation|50 to 100 hum<br>labeled respo|an-<br>nses|Cohen's kappa judge<br>vs human|Kappa at least 0.6|
|C<br>Performance|Locust load t<br>ONNX bench|est;<br>marks|p50/p95/p99,<br>throughput, macro-F1<br>delta|Int8 F1 drop at most 1<br>point; p95 targets in<br>NFR-1 and NFR-2|
|D RAG|Fixed questio<br>with expecte|n set<br>d sources|Groundedness,<br>citation precision|Groundedness at least<br>0.85|
|0. Impleme<br>Emotion|ntation R<br>Conversation<br>held-out test|oadmap<br>-level|<br>Macro-F1 vs baselines|DistilBERT beats TF-IDF<br>baseline; limitations<br>documented|
|Phase|Weeks|Deliverab|les||
|0. Foundation|1|Honest R<br>Docker, C|EADME, CLAUDE.md, rep<br>I skeleton|o structure,|
|1. Core service|1 to 2|FastAPI,<br>side LLM|auth, database, chat endp<br>, fixed chat UI|oint with server-|
|2. Emotion mod|el<br>1|Fixed pip<br>metrics,|eline, conversation-level s<br>ONNX export|plit, baselines,|
|3. Safety (A)|1 to 2|Rules, cla<br>suite in C|ssifier, LLM check, labele<br>I|d set, red-team|
|4. RAG (D)|1|Corpus in<br>grounde|gestion, retrieval, citatio<br>dness metrics|ns,|
|5. Evaluation (B)|<br>1|Rubric, ju|dge, human labels, experi|ment runner|



## 10. Implementation Roadmap 

Page 15 of 16 

SENTIMI 2.0: Software Requirements Specification 

|Phase|Weeks|Deliverables|
|---|---|---|
|6. Performance (C)|1|Quantization, streaming, caching, rate limits, load-<br>test report|
|7. Polish|1|Deployment, mood timeline, threat model, demo<br>video, results README|



## 11. Risks and Mitigations 

|Risk|Impact|Mitigation|
|---|---|---|
|Safety false negatives|High|Recall-first threshold; layered checks; fixed<br>responses; regression set|
|Over-claiming therapeutic<br>value|High|Disclaimer, no diagnosis language, review<br>prompts in red-team suite|
|Label noise in dataset|Medium|Coarse label grouping; documented limitation;<br>error analysis|
|LLM API cost or outage|Medium|Caching, fallback message, rate limits|
|Scope too large|High|Build in phase order; cut mood timeline and<br>admin UI first|
|Copyright in RAG corpus|Medium|Only openly licensed sources with license<br>recorded per document|



Page 16 of 16 

