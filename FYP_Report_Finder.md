# FINDER — AN AI-POWERED LOST AND FOUND MANAGEMENT SYSTEM

**A Final Year Project Report**

Submitted in partial fulfilment of the requirements for the degree of
**Bachelor of Science in Computer Science and Engineering**

---

**Submitted by:** _[Student Name]_
**Student ID:** _[ID]_
**Session:** _[Session]_

**Supervised by:** _[Supervisor Name, Designation]_

**Department of Computer Science and Engineering**
_[University Name]_

_[Month, Year]_

---

## DECLARATION

I hereby declare that this project report titled **"Finder — An AI-Powered Lost and Found Management System"** is the result of my own work carried out under the supervision of _[Supervisor Name]_. The work presented here has not been submitted elsewhere for the award of any other degree or diploma. All external sources of information have been duly acknowledged and cited in accordance with IEEE referencing conventions.

**Signature:** ___________________  **Date:** ___________

---

## ACKNOWLEDGEMENT

I express my sincere gratitude to my supervisor, _[Supervisor Name]_, for continuous guidance and constructive criticism throughout the development of this project. I am thankful to the Department of Computer Science and Engineering, _[University Name]_, for providing the resources and academic environment necessary to complete this work. Finally, I thank my family and peers for their support and encouragement.

---

## ABSTRACT

Locating missing persons and recovering lost identity documents remain slow, fragmented, and largely manual processes in many developing regions. Reports are typically distributed across police stations, printed notices, and unmoderated social-media groups, none of which are semantically searchable. Consequently, a "lost" report and a corresponding "found" report describing the same individual may coexist for weeks without ever being correlated, because correlation depends entirely on a human noticing the resemblance.

This project presents **Finder**, an AI-powered lost-and-found management system that automates this correlation. The system comprises a cross-platform **Flutter** client, a **FastAPI** application server implemented according to Clean Architecture principles, and a **Supabase** backend providing PostgreSQL persistence, authentication, object storage, and real-time messaging. Three artificial-intelligence components are integrated: **DeepFace** with the ArcFace model generates 512-dimensional facial embeddings stored in PostgreSQL through the `pgvector` extension; **EasyOCR** extracts owner names and document numbers from photographs of identity documents in Bangla and English; and **Sentence-Transformers** produces multilingual semantic embeddings of free-text descriptions.

A weighted multi-modal matching engine combines five independent similarity signals — facial similarity (50%), semantic description similarity (20%), geographic proximity (15%), age proximity (10%), and gender agreement (5%) — into a single confidence score. When a report is submitted, matching executes asynchronously in a background worker thread, persists qualifying matches, and emits an internal event that triggers in-app notifications to both parties. Users may then confirm or decline a proposed match; confirmation unlocks a real-time chat channel, ensuring that personal contact details are never exposed before mutual consent.

The system was implemented and validated end-to-end against a live Supabase deployment. Functional testing confirmed correct operation of the complete user journey from registration through report submission, automated matching, notification delivery, match confirmation, and real-time conversation. A structured defect-analysis phase identified and resolved forty-one defects spanning five severity classes, including a data-mapping defect in which `pgvector` columns returned by PostgREST as serialized strings silently disabled facial matching, and an authorization defect permitting insecure direct object references on report modification endpoints. The report documents the architecture, implementation, verification methodology, and defect analysis in full, and concludes with an evaluation of limitations and directions for future work.

**Keywords:** Face Recognition, Optical Character Recognition, Semantic Similarity, Vector Databases, Clean Architecture, FastAPI, Flutter, Supabase, Missing Persons, Multi-modal Matching.

---

## TABLE OF CONTENTS

| Chapter | Title | Page |
|---|---|---|
| — | Declaration | ii |
| — | Acknowledgement | iii |
| — | Abstract | iv |
| 1 | Introduction | 1 |
| 2 | Literature Review | 2 |
| 3 | System Analysis | 3 |
| 4 | System Design | 4 |
| 5 | Implementation | 5 |
| 6 | Testing and Results | 6 |
| 7 | Conclusion and Future Work | 7 |
| — | Appendices | A |
| — | Glossary | B |
| — | Abbreviations | C |
| — | References | D |

_(Page numbers to be regenerated after final formatting.)_

---
---

# CHAPTER 1 — INTRODUCTION

## 1.1 Introduction

The problem of reuniting lost persons and lost property with their rightful owners is among the oldest coordination problems in civil society. Its difficulty is not one of goodwill — communities are generally willing to help — but one of *information matching*. A person who has lost a family member and a person who has found a disoriented stranger both possess partial information about the same individual, yet they are typically unaware of each other's existence. The task of connecting these two information holders has historically been delegated to human intermediaries: police officers, community leaders, radio broadcasters, and more recently, social-media administrators.

Human intermediation scales poorly. As the number of open reports grows, the number of possible report pairs grows quadratically, and no individual can plausibly hold the entire corpus in working memory. The result is a system in which matches are discovered by coincidence rather than by process.

This project addresses that deficiency directly. **Finder** is a mobile-first lost-and-found platform in which the correlation step is performed automatically by machine learning. Every report submitted to the system — whether concerning a missing person or a lost identity document — is converted into a set of machine-comparable representations: a facial embedding vector, a semantic text embedding, and structured demographic and geographic attributes. Each new report is then scored against the existing corpus of opposite-type reports, and any pair exceeding a configured confidence threshold is recorded as a candidate match and surfaced to both users as a notification.

The system is designed for a bilingual (Bangla and English) user population and for the administrative geography of Bangladesh, in which locations are expressed as division–district pairs. It deliberately adopts a *human-in-the-loop* posture: the system proposes matches but never asserts identity, and contact between users is mediated through an in-application chat channel that only becomes available after both parties have explicitly confirmed the match.

## 1.2 Background

Three technological developments make the automated approach described above feasible today in a way that it was not a decade ago.

**Deep metric learning for face recognition.** The introduction of DeepFace [1] demonstrated that deep convolutional networks could approach human-level accuracy on unconstrained face verification. Subsequent work replaced classification objectives with metric-learning objectives that produce embeddings directly comparable by distance: FaceNet [2] introduced triplet loss, and ArcFace [3] introduced an additive angular margin loss that yields highly discriminative embeddings on a hypersphere. The practical consequence is that a face can be reduced to a fixed-length numeric vector, and the similarity of two faces becomes a cosine-distance computation — an operation cheap enough to perform across an entire database.

**Sentence-level semantic embeddings.** Transformer architectures [4] and the BERT family of pretrained language models [5] enabled contextual text representation, but the original models were unsuited to similarity comparison because deriving a sentence vector required expensive pairwise inference. Sentence-BERT [6] resolved this using a siamese training configuration that produces sentence embeddings comparable by cosine similarity. Multilingual variants extend this capability across languages, which is essential for a deployment in which one user may write "কালো চুল, নীল শার্ট" and another "black hair, blue shirt" while describing the same person.

**Vector-capable relational databases.** The `pgvector` extension [7] adds a native vector column type and distance operators to PostgreSQL. This allows embeddings to be stored alongside the relational records they describe, preserving referential integrity and transactional semantics rather than requiring a separate specialized vector store. For a project of this scale, this substantially reduces operational complexity.

Concurrently, backend and client tooling has matured. **FastAPI** provides an asynchronous Python web framework with automatic OpenAPI documentation and Pydantic-based validation. **Flutter** enables a single Dart codebase to target Android, iOS, and the web. **Supabase** packages PostgreSQL, JWT-based authentication, object storage, and WebSocket real-time subscriptions behind a coherent managed interface. Together these permit a small team to construct a system that would previously have required substantial infrastructure engineering.

## 1.3 Problem Statement

Existing practice for reporting and recovering lost persons and documents suffers from five specific, addressable deficiencies:

1. **Reports are stored as unstructured, non-comparable text.** A police register entry or a social-media post is human-readable but not machine-comparable. No automated process can determine that two such entries describe the same person.

2. **Correlation is manual and therefore does not scale.** Discovering a match requires a human to hold both reports in mind simultaneously. As report volume increases, the probability of any given pair being co-examined falls sharply.

3. **Reports are fragmented across disconnected repositories.** A lost report filed at one police station and a found report posted to a community group occupy entirely separate information spaces with no interconnection.

4. **Contact information is exposed prematurely.** Public notices routinely publish telephone numbers, exposing distressed families to fraudulent callers and extortion attempts at their most vulnerable moment.

5. **Language and literacy barriers constrain participation.** Systems available only in English exclude a substantial portion of the population in regions such as Bangladesh, and systems requiring precise textual data entry exclude users with limited literacy.

The core research and engineering question addressed by this project is therefore:

> *Can a mobile-accessible system automatically and reliably correlate lost and found reports using multi-modal artificial intelligence — combining facial recognition, optical character recognition, and multilingual semantic text similarity — while preserving user privacy and requiring no specialized technical skill from the reporting user?*

## 1.4 Objectives

### 1.4.1 General Objective

To design, implement, and validate an AI-powered lost-and-found management system that automatically identifies probable correspondences between lost and found reports and mediates privacy-preserving contact between the associated users.

### 1.4.2 Specific Objectives

1. To develop a cross-platform mobile application enabling users to submit, browse, search, and manage lost and found reports for both persons and identity documents.
2. To implement a secure authentication and authorization layer using JWT-based session management, with resource-ownership enforcement on all mutating operations.
3. To integrate a deep facial-recognition pipeline producing 512-dimensional ArcFace embeddings, persisted in PostgreSQL via the `pgvector` extension.
4. To integrate a bilingual (Bangla/English) optical character recognition pipeline that extracts owner names and document numbers from identity-document photographs and automatically populates the submission form.
5. To design and implement a weighted multi-modal matching engine that fuses facial, semantic, geographic, age, and gender similarity into a single interpretable confidence score.
6. To implement an event-driven notification subsystem that informs both parties when a probable match is detected.
7. To implement a real-time chat subsystem that becomes accessible only after both parties confirm a proposed match, thereby withholding personal contact information until mutual consent is established.
8. To structure the backend according to Clean Architecture using the Repository Pattern, an explicit Service Layer, and Dependency Injection, in order to achieve testability and maintainability.
9. To validate the complete system through unit, integration, and system testing, and to document the defects identified and resolved during verification.

## 1.5 Scope

### 1.5.1 Within Scope

The delivered system encompasses the following:

- User registration, authentication, session restoration, and sign-out.
- Submission of **lost person** and **found person** reports, each comprising a photograph, name, age, gender, division, district, contact number, and free-text description.
- Submission of **lost document** and **found document** reports for national identity cards, passports, driving licences, birth certificates, and educational certificates.
- Automatic extraction of the owner's name and document number from a document photograph via OCR, with automatic form population.
- Automatic generation and persistence of facial embeddings for every person report.
- Automated background matching of each newly submitted report against the corpus of opposite-type reports.
- Persistence of qualifying matches with per-component score breakdown and a categorical confidence level.
- In-application notification of both parties upon match detection, with real-time delivery.
- A match-detail screen presenting both reports, the similarity breakdown, and confirm/decline actions.
- A real-time one-to-one chat channel unlocked upon match confirmation, supporting text and image messages, read receipts, and unread counts.
- A unified feed with lost/found filtering, keyword and location search, and user profile management with personal report history and statistics.
- Bilingual user interface (English and Bangla) with runtime language switching.

### 1.5.2 Outside Scope

The following are explicitly excluded from the present work:

- Push notifications to devices in the background (only in-application notifications are implemented).
- Integration with official law-enforcement or governmental databases.
- Payment, reward, or bounty mechanisms.
- Video-based or CCTV-stream face search.
- Administrative moderation dashboards and content-review workflows.
- Formal biometric identity verification of registering users.
- Native desktop distribution, although the Flutter codebase compiles for these targets.

## 1.6 Motivation

The motivation for this work is both social and technical.

**Socially**, the loss of a family member — particularly a child, an elderly relative with cognitive impairment, or a person with a psychiatric condition — represents an acute crisis in which the effectiveness of the first hours is decisive. Families in this situation are frequently obliged to act as their own investigators: printing notices, visiting hospitals and shelters, and posting appeals to social media. Meanwhile, individuals who encounter a disoriented stranger often wish to help but have no efficient channel through which to do so. The information required to resolve the situation frequently exists on both sides; only the connection is missing. Automating that connection is a small technical intervention with a disproportionately large human consequence.

The loss of identity documents constitutes a related and more frequent hardship. In contexts where a national identity card is prerequisite to banking, examination, employment, and welfare access, its loss can suspend a person's administrative existence for weeks. Recovered documents are commonly held by finders who have no practical mechanism for locating the owner.

**Technically**, the project offers the opportunity to integrate several distinct machine-learning modalities into a single coherent production system, and to confront the engineering realities that such integration entails: managing model loading without blocking an asynchronous event loop, persisting and retrieving high-dimensional vectors through a REST abstraction, designing a fusion scoring function over heterogeneous signals, and enforcing privacy constraints across an event-driven notification pipeline. These challenges are representative of contemporary applied machine-learning engineering and provide substantial pedagogical value.

## 1.7 Expected Outcomes

On completion, the project is expected to deliver:

1. **A functioning cross-platform application** through which users can register, submit reports with photographs, browse and search the corpus, receive automated match notifications, confirm matches, and communicate in real time.

2. **A production-grade backend service** exposing a documented, versioned REST API under `/api/v1`, organized into router, service, and repository layers with dependency injection, uniform response envelopes, and centralized exception handling.

3. **A validated multi-modal matching engine** whose weighted scoring function has been verified to produce high-confidence matches for genuine correspondences while remaining resilient to missing or degraded input signals.

4. **A normalized relational schema** with vector support, row-level security policies, and referential integrity constraints, deployable through idempotent SQL migration scripts.

5. **A verification record** documenting the unit, integration, and system testing performed, together with a structured catalogue of the defects identified and the corrective actions applied.

6. **A reusable architectural reference** demonstrating the application of Clean Architecture to an AI-integrated web service — specifically, the isolation of model inference behind engine abstractions such that the persistence and transport layers remain independent of the machine-learning implementation.

---
---

# CHAPTER 2 — LITERATURE REVIEW

## 2.1 Introduction

This chapter reviews the technical foundations upon which the proposed system is constructed and surveys the categories of system currently used to address lost-and-found coordination. The review proceeds from the underlying algorithmic literature — face recognition, optical character recognition, and semantic textual similarity — to architectural literature, and thereafter to an assessment of deployed systems and their limitations. The chapter concludes by positioning the proposed solution against existing approaches.

## 2.2 Review of Enabling Technologies

### 2.2.1 Deep Face Recognition

Face recognition research underwent a decisive transition with the application of deep convolutional networks. Taigman *et al.* [1] introduced DeepFace, employing 3-D alignment followed by a nine-layer network, and reported accuracy approaching human performance on the Labeled Faces in the Wild (LFW) benchmark [8]. The significance of this work lay less in the specific architecture than in its demonstration that learned representations could surpass hand-engineered features for unconstrained facial imagery.

Schroff *et al.* [2] subsequently proposed FaceNet, which abandoned the classification-plus-feature-extraction paradigm in favour of directly learning an embedding space under a triplet loss, such that Euclidean distance in the embedding space corresponds to facial dissimilarity. This reformulation is architecturally consequential for systems such as the one described here: it means recognition reduces to vector comparison, and no model inference is required at query time once embeddings have been computed.

Deng *et al.* [3] refined the objective further with ArcFace, introducing an additive angular margin penalty applied to the angle between the feature vector and its class centre. ArcFace produces embeddings with greater inter-class separability and intra-class compactness, and reports state-of-the-art results on LFW and related benchmarks. ArcFace is the model selected for the present system, primarily because its 512-dimensional output offers a favourable balance between discriminative power and storage cost, and because it is well supported by the DeepFace framework.

Face *detection* — locating and aligning faces prior to embedding — is a distinct sub-problem. RetinaFace [9] performs single-shot multi-level localization with high accuracy on challenging imagery, though at greater computational expense than classical cascade detectors. The present system permits the detector backend to be configured, defaulting to a lightweight detector for CPU-only deployment.

The DeepFace framework [10], [11] provides a unified Python interface over these models, abstracting detection, alignment, normalization, and embedding extraction. Its adoption in this project reflects a deliberate engineering decision to consume a maintained framework rather than to reimplement published architectures, allowing effort to be directed toward system integration.

### 2.2.2 Optical Character Recognition

Scene-text recognition is conventionally decomposed into detection and recognition stages. For detection, Baek *et al.* [12] proposed CRAFT (Character Region Awareness for Text Detection), which localizes individual character regions and infers affinity between adjacent characters, enabling robust detection of curved and irregularly arranged text. For recognition, convolutional–recurrent architectures with connectionist temporal classification remain the prevailing approach.

EasyOCR [13] combines a CRAFT-based detector with a recognition network and provides pretrained weights for more than eighty languages, including Bangla. Bangla presents particular difficulties for optical recognition: it employs a complex conjunct-consonant orthography, a continuous headline (*matra*) connecting characters within a word, and vowel signs that may appear before, after, above, or below their base consonant. Recognition accuracy for Bangla consequently remains below that achieved for Latin scripts. The present system accommodates this reality by treating OCR output as *suggested* form input subject to user correction, rather than as authoritative data.

### 2.2.3 Semantic Textual Similarity

Lexical overlap measures such as the Jaccard index quantify token intersection but cannot recognize that "black hair" and "dark hair" express near-identical meaning, nor that a Bangla description and its English translation are semantically equivalent. Distributed representation addresses this deficiency.

The transformer architecture [4] and the BERT pretraining paradigm [5] produce deeply contextual token representations. However, as Reimers and Gurevych [6] observe, using BERT for similarity comparison requires feeding both sentences jointly through the network, making exhaustive pairwise comparison computationally prohibitive. Their Sentence-BERT modification employs siamese and triplet network structures to produce fixed-size sentence embeddings whose cosine similarity approximates semantic similarity, reducing the cost of comparing *n* sentences from O(n²) inference passes to *n* passes plus O(n²) inexpensive vector operations.

The present system employs the multilingual `paraphrase-multilingual-MiniLM-L12-v2` model, which projects text from multiple languages into a shared embedding space. This property is directly exploited: a description authored in Bangla and one authored in English describing the same individual will occupy proximate regions of the space and therefore yield a high similarity score.

### 2.2.4 Vector Storage in Relational Databases

Storing embeddings introduces a persistence design decision. Dedicated vector databases offer optimized approximate-nearest-neighbour indexing but introduce a second data store requiring independent operation and consistency management with the primary relational store. The `pgvector` extension [7] provides an alternative by adding a native vector type and distance operators to PostgreSQL, permitting embeddings to reside in the same table as the records they describe, governed by the same transactions, constraints, and access-control policies.

For the corpus sizes anticipated in this project, exact search over a candidate set pre-filtered by geography is entirely adequate, and the operational simplicity of a single data store outweighs the indexing sophistication of a specialized alternative. This project therefore adopts `pgvector`, declaring `face_embedding vector(512)` directly on the reports table.

### 2.2.5 Software Architecture

Martin's Clean Architecture [14] prescribes organizing software into concentric layers with dependencies directed inward toward domain logic, such that business rules remain independent of frameworks, user interface, and persistence mechanisms. The Repository Pattern [15] complements this by abstracting data access behind a collection-like interface, permitting the persistence technology to be substituted without disturbing business logic. Evans' Domain-Driven Design [16] contributes the concept of an explicit service layer encapsulating operations that do not naturally belong to a single entity.

These principles are directly applicable to AI-integrated systems, in which model inference constitutes a volatile external dependency analogous to a database or third-party API. By confining inference behind engine abstractions (`FaceEngine`, `DescriptionEngine`, `OCREngine`), the present system ensures that substituting a recognition model requires no modification to services, repositories, or routers.

## 2.3 Existing Systems

### 2.3.1 Manual Reporting to Law Enforcement

The conventional procedure requires physical attendance at a police station to file a report, which is recorded in a register or a local records system. **Strengths:** legal standing; access to investigative authority. **Weaknesses:** records are typically confined to the recording jurisdiction; the format is unstructured narrative text; there is no automated cross-referencing between a missing-person report filed in one district and an unidentified-person report filed in another; and the citizen has no visibility into progress.

### 2.3.2 National Missing-Persons Databases

Several jurisdictions operate centralized repositories — the United States National Missing and Unidentified Persons System being the most frequently cited example — which hold structured records of missing persons and unidentified remains and expose limited public search interfaces. **Strengths:** national coverage; structured fields; some analytical support. **Weaknesses:** entry is typically mediated by officials rather than citizens; matching remains substantially analyst-driven; coverage is confined to the operating jurisdiction; and comparable infrastructure is absent in many developing regions.

### 2.3.3 Social Media Groups and Public Appeals

In practice, a large share of contemporary lost-and-found activity occurs on general-purpose social platforms through community groups and shared posts. **Strengths:** zero cost; immediate reach; strong network effects; no technical barrier. **Weaknesses:** the platform possesses no concept of a "report" and therefore cannot perform structured matching; posts are ordered by engagement rather than relevance; discovery depends on algorithmic distribution; personal contact details are published openly; content is unverified and susceptible to fraud; and posts become irretrievable once displaced from the feed.

### 2.3.4 Facial-Recognition Initiatives for Missing Persons

Several police organizations have deployed facial-recognition systems that compare photographs of unidentified individuals — particularly children in shelters — against databases of missing-person photographs, with reported successes in identifying individuals whose cases had remained unresolved for extended periods. **Strengths:** demonstrates the practical efficacy of automated facial matching at scale. **Weaknesses:** access is restricted to authorized personnel; citizens can neither submit nor query; and the systems are single-modality, relying on facial data alone without semantic, geographic, or demographic corroboration.

### 2.3.5 Generic Lost-and-Found Applications

A number of commercial and community applications address lost *property* — keys, luggage, pets — typically through category-tagged listings with keyword search. **Strengths:** structured listings; category filtering; sometimes geofenced alerts. **Weaknesses:** matching is limited to keyword and category filters; there is no biometric capability; identity documents are rarely modelled as a first-class category; and localization for Bangla and for Bangladeshi administrative geography is absent.

## 2.4 Limitations of Existing Systems

Synthesizing the foregoing survey, six limitations recur across existing approaches:

| # | Limitation | Consequence |
|---|---|---|
| L1 | Absence of automated correlation | Matching depends on human coincidence; effectiveness degrades as volume grows |
| L2 | Unstructured data capture | Records are not machine-comparable, precluding algorithmic analysis |
| L3 | Single-modality matching where automation exists | Facial-only systems fail on poor-quality imagery; keyword-only systems fail on paraphrase and translation |
| L4 | Premature exposure of contact details | Distressed families are exposed to fraud and harassment |
| L5 | Fragmentation across repositories | Corresponding reports may never occupy the same searchable space |
| L6 | Linguistic and literacy barriers | Monolingual, text-entry-dependent systems exclude significant user populations |

## 2.5 Proposed Solution

Finder is proposed as a direct response to each identified limitation.

**Addressing L1 and L2 — structured capture and automated correlation.** Reports are captured through constrained forms yielding typed attributes (name, age, gender, division, district, description, photograph) rather than free narrative. Each submission is immediately transformed into machine-comparable representations, and matching executes automatically against the opposite-type corpus without any user action. Correlation therefore becomes a deterministic system process rather than a fortuitous human observation.

**Addressing L3 — multi-modal fusion.** Rather than relying on a single signal, the matching engine computes five independent similarity components and combines them under a weighted linear model. Facial similarity carries the greatest weight as the strongest identity evidence, but the remaining components permit a match to be surfaced even when facial evidence is weak or absent — for instance where the photograph is poorly lit or the face partially occluded. Conversely, corroborating agreement across demographic and geographic components increases confidence in a facially-driven match. This graceful degradation is a principal design property of the system.

**Addressing L4 — consent-gated contact.** Personal contact information is never published in the feed or in notifications. A detected match generates a notification that reveals only the existence of a probable correspondence and its confidence. Both parties may inspect the match detail, and communication is possible exclusively through an in-application chat channel that the system unlocks only after the match has been confirmed. Users thus control disclosure of their identity and contact details.

**Addressing L5 — unified repository.** All reports, irrespective of type or originating district, reside in a single logical corpus. Matching is not partitioned by jurisdiction; geography participates as a scoring component and as a candidate pre-filter, not as a hard boundary.

**Addressing L6 — bilingual, low-literacy-tolerant interaction.** The interface supports English and Bangla with runtime switching. The semantic matching model is multilingual, so descriptions authored in different languages remain comparable. For document reports, OCR removes the requirement to transcribe names and identifier numbers manually: the user photographs the document and the system populates the form.

## 2.6 Comparison with Existing Systems

**Table 2.1 — Comparative evaluation of lost-and-found approaches**

| Criterion | Manual / Police | National DB | Social Media | FR Initiatives | Generic L&F Apps | **Finder (Proposed)** |
|---|---|---|---|---|---|---|
| Citizen self-service submission | Partial | No | Yes | No | Yes | **Yes** |
| Structured, typed data capture | No | Yes | No | Partial | Partial | **Yes** |
| Automated matching | No | Partial | No | Yes | No | **Yes** |
| Face recognition | No | No | No | Yes | No | **Yes (ArcFace, 512-d)** |
| Document OCR | No | No | No | No | No | **Yes (Bangla + English)** |
| Semantic text matching | No | No | No | No | Keyword only | **Yes (multilingual SBERT)** |
| Multi-modal score fusion | No | No | No | No | No | **Yes (5 components)** |
| Geographic scoring | Implicit | Yes | No | No | Partial | **Yes (division/district)** |
| Automatic notification of both parties | No | No | No | No | Partial | **Yes (real-time)** |
| Contact details withheld pre-consent | N/A | N/A | **No** | N/A | No | **Yes** |
| Confirm / decline workflow | No | No | No | No | No | **Yes** |
| In-app real-time chat | No | No | Platform DM | No | Partial | **Yes** |
| Bangla language support | Partial | No | User-generated | No | No | **Yes** |
| Identity documents as first-class entity | Partial | No | No | No | No | **Yes** |
| Cost to citizen | Travel/time | Free | Free | N/A | Free/Freemium | **Free** |
| Operates without official intermediary | No | No | Yes | No | Yes | **Yes** |

Table 2.1 indicates that the distinguishing contribution of the proposed system is not any individual capability — facial recognition, OCR, and semantic similarity are each independently established — but rather their *integration* within a consent-governed workflow accessible directly to citizens. No surveyed system combines multi-modal automated matching with a confirmation gate and mediated communication.

## 2.7 Research Gap

The literature and the surveyed deployments together reveal a specific gap. Automated identity matching has been demonstrated to be effective, but is presently confined to institutional actors operating single-modality systems. Citizen-accessible platforms, conversely, offer breadth of participation but no automation whatsoever. Neither category addresses the privacy hazard inherent in public appeals, and neither provides multi-modal fusion capable of degrading gracefully when one signal is unavailable.

This project occupies that gap: a citizen-accessible, multi-modal, consent-governed matching system, localized for a bilingual population, and constructed on a maintainable layered architecture suitable for continued development.

---
---

# CHAPTER 3 — SYSTEM ANALYSIS

## 3.1 Introduction

System analysis translates the objectives established in Chapter 1 into a precise specification of what the system must do, how well it must do it, and whether its construction is practicable within the available constraints. This chapter presents the requirement elicitation approach, enumerates functional and non-functional requirements, assesses feasibility across five dimensions, and models system behaviour through use cases.

## 3.2 Requirement Analysis

### 3.2.1 Elicitation Approach

Requirements were derived from three sources. First, **process analysis** of the existing manual workflow identified the discrete steps a citizen currently performs when reporting a loss, and the points at which that workflow fails. Second, **competitive analysis** of the system categories surveyed in Chapter 2 identified capabilities users have come to expect and gaps they consistently encounter. Third, **technical constraint analysis** established the boundaries imposed by the selected technology stack — notably that facial embedding generation is computationally expensive and cannot be performed synchronously within an interactive request without degrading responsiveness.

### 3.2.2 Stakeholder Identification

| Stakeholder | Role | Principal Interest |
|---|---|---|
| Reporting User (Lost) | Submits reports concerning a missing person or lost document | Rapid, reliable identification of correspondences |
| Reporting User (Found) | Submits reports concerning an encountered person or recovered document | Straightforward means of returning the person or item |
| Matched Pair | Two users linked by a confirmed match | Safe, private communication channel |
| System Administrator | Operates the deployment | Stability, observability, data integrity |
| Future Integrator | Extends the system | Comprehensible, modifiable architecture |

### 3.2.3 Requirement Prioritization

Requirements are prioritized using the MoSCoW scheme: **M** (Must have) denotes functionality without which the system fails its purpose; **S** (Should have) denotes functionality of substantial value that could be deferred; **C** (Could have) denotes desirable enhancement.

## 3.3 Functional Requirements

**Table 3.1 — Functional requirements**

| ID | Requirement | Description | Priority |
|---|---|---|---|
| FR-01 | User registration | The system shall permit a user to register with email, password, full name, telephone number, and district, and shall create a corresponding profile record. | M |
| FR-02 | User authentication | The system shall authenticate users by email and password and issue a JWT access token. | M |
| FR-03 | Session restoration | The system shall restore an authenticated session on application restart without requiring re-entry of credentials. | M |
| FR-04 | Sign out | The system shall terminate the session and invalidate the local token. | M |
| FR-05 | Create lost person report | The system shall accept name, age, gender, division, district, contact number, description, last-seen date, and a photograph. | M |
| FR-06 | Create found person report | The system shall accept the equivalent attribute set for an encountered individual. | M |
| FR-07 | Create lost document report | The system shall accept document type, owner name, document number, location, date, telephone, description, and a photograph. | M |
| FR-08 | Create found document report | The system shall accept the equivalent attribute set for a recovered document. | M |
| FR-09 | Image upload | The system shall upload submitted photographs to object storage and persist the resulting public URL against the report. | M |
| FR-10 | OCR extraction | The system shall extract the owner name and document number from a document photograph and populate the corresponding form fields. | M |
| FR-11 | Face embedding generation | The system shall generate a 512-dimensional facial embedding for every person report and persist it as a vector column. | M |
| FR-12 | Automated matching | Upon submission of a report, the system shall automatically evaluate it against all active reports of the opposite type. | M |
| FR-13 | Multi-modal scoring | The system shall compute facial, semantic, geographic, age, and gender similarity and combine them under configured weights. | M |
| FR-14 | Match persistence | The system shall persist matches exceeding the configured threshold, recording the composite score, component breakdown, and confidence level. | M |
| FR-15 | Duplicate match prevention | The system shall not create duplicate match records for the same report pair. | M |
| FR-16 | Match notification | The system shall generate an in-application notification for both associated users upon match creation. | M |
| FR-17 | Real-time notification delivery | The system shall deliver notifications to connected clients without requiring manual refresh. | S |
| FR-18 | Notification listing | The system shall present a paginated notification list with read/unread status and an unread count. | M |
| FR-19 | Mark as read | The system shall permit marking an individual notification, or all notifications, as read. | M |
| FR-20 | Match detail view | The system shall present both reports, the similarity breakdown, and the counterpart user's non-sensitive profile summary. | M |
| FR-21 | Match confirmation | The system shall permit a participant to confirm a proposed match. | M |
| FR-22 | Match rejection | The system shall permit a participant to decline a proposed match. | M |
| FR-23 | Status-change notification | The system shall notify the counterparty when a match is confirmed or declined. | S |
| FR-24 | Chat initiation | The system shall create a conversation only when the match status is confirmed and the requester is a participant. | M |
| FR-25 | Message exchange | The system shall permit exchange of text and image messages within a conversation. | M |
| FR-26 | Real-time message delivery | The system shall deliver messages to the recipient without manual refresh. | M |
| FR-27 | Read receipts | The system shall mark messages as read when displayed to the recipient. | S |
| FR-28 | Unread message count | The system shall expose an aggregate unread message count. | S |
| FR-29 | Conversation list | The system shall list conversations with counterpart identity and most recent message. | M |
| FR-30 | Unified feed | The system shall present person and document reports of both types in reverse-chronological order. | M |
| FR-31 | Feed filtering | The system shall permit filtering by lost/found status. | M |
| FR-32 | Search | The system shall support keyword search across name, description, and location, with category and location filters. | M |
| FR-33 | Report deletion | The system shall permit an author to soft-delete their own report. | M |
| FR-34 | Deleted-record exclusion | The system shall exclude soft-deleted records from feed, search, profile, and statistics. | M |
| FR-35 | Ownership enforcement | The system shall reject modification or deletion attempts by users other than the report author. | M |
| FR-36 | Profile management | The system shall permit viewing and editing of profile attributes and profile photograph. | M |
| FR-37 | User statistics | The system shall present the authenticated user's report counts by type. | S |
| FR-38 | User report history | The system shall list the authenticated user's own reports. | M |
| FR-39 | Bilingual interface | The system shall support English and Bangla with runtime switching. | S |
| FR-40 | Theme selection | The system shall support light and dark presentation. | C |

## 3.4 Non-Functional Requirements

**Table 3.2 — Non-functional requirements**

| ID | Category | Requirement | Acceptance Criterion |
|---|---|---|---|
| NFR-01 | Performance | Read endpoints shall respond promptly under normal load | Feed and notification retrieval complete within 10 s over the observed development network |
| NFR-02 | Performance | Report submission shall complete within an acceptable interactive window | Submission including upload and embedding completes within 60 s on CPU-only hardware |
| NFR-03 | Performance | Model loading shall not be incurred per request | Models are loaded once at process start and reused |
| NFR-04 | Responsiveness | Machine-learning inference shall not block the asynchronous event loop | All inference dispatched to worker threads |
| NFR-05 | Security | All data-bearing endpoints shall require authentication | Requests without a valid bearer token receive HTTP 401 |
| NFR-06 | Security | Tokens shall be cryptographically verified | Verification performed against the identity provider; unsigned decoding is not permitted |
| NFR-07 | Security | Mutating operations shall enforce resource ownership | Non-owner attempts receive HTTP 403 |
| NFR-08 | Security | Uploaded file names shall be sanitized | Path separators and traversal sequences removed prior to storage-key construction |
| NFR-09 | Security | Uploads shall be constrained by type and size | Only JPEG/PNG accepted; maximum 10 MB |
| NFR-10 | Privacy | Contact details shall not be disclosed prior to match confirmation | Notification and feed payloads exclude counterpart telephone and email |
| NFR-11 | Privacy | Internal embeddings shall not be transmitted to clients | Vector fields stripped from all API responses |
| NFR-12 | Reliability | Failure of a machine-learning component shall not prevent report submission | Embedding failure yields a neutral vector; the report is persisted |
| NFR-13 | Reliability | Background matching failure shall not affect the submission response | Matching executes asynchronously with independent error handling |
| NFR-14 | Reliability | Duplicate concurrent matching for a report shall be prevented | In-process job registry enforces single execution per report identifier |
| NFR-15 | Usability | The interface shall be operable by non-technical users | Report submission achievable within a single scrollable form |
| NFR-16 | Usability | System state shall be communicated | Loading, empty, error, and success states present on all asynchronous screens |
| NFR-17 | Maintainability | Layer responsibilities shall be strictly separated | Routers contain no database access; services contain no SDK calls |
| NFR-18 | Maintainability | Dependencies shall be injected rather than constructed inline | All service and repository dependencies supplied via the DI mechanism |
| NFR-19 | Portability | The client shall target multiple platforms from one codebase | Android, iOS, and web build from the same source |
| NFR-20 | Scalability | Matching cost shall be bounded independent of corpus growth | Candidate set capped by configuration and pre-filtered geographically |
| NFR-21 | Interoperability | The API shall be self-documenting | OpenAPI specification generated automatically |
| NFR-22 | Data integrity | Referential integrity shall be enforced at the database level | Foreign-key constraints on all relationships |
| NFR-23 | Auditability | Significant operations shall be logged | Structured logs with timestamp, module, operation, and duration |

## 3.5 Feasibility Study

### 3.5.1 Technical Feasibility

All required capabilities are available as mature, openly licensed components. Facial embedding is provided by DeepFace/ArcFace, optical recognition by EasyOCR, and semantic embedding by Sentence-Transformers, each distributed with pretrained weights that eliminate any requirement for model training or labelled data collection. PostgreSQL with `pgvector` supplies vector persistence. FastAPI and Flutter are established frameworks with substantial documentation.

The principal technical risk identified during analysis was computational: facial embedding extraction on CPU-only hardware requires several seconds per image, and the semantic model requires approximately 471 MB of weights that must be downloaded on first use. This risk was mitigated architecturally by (i) loading all models once during application startup rather than on first request, and (ii) dispatching all inference to worker threads via `asyncio.to_thread` so that the asynchronous event loop remains responsive. Both mitigations were implemented and verified. The project is therefore assessed as **technically feasible**.

### 3.5.2 Economic Feasibility

**Table 3.3 — Cost analysis**

| Component | Provision | Cost |
|---|---|---|
| Flutter SDK | Open source (BSD) | Nil |
| FastAPI, Uvicorn, Pydantic | Open source (MIT) | Nil |
| DeepFace, EasyOCR, Sentence-Transformers | Open source with pretrained weights | Nil |
| PostgreSQL, pgvector | Open source | Nil |
| Supabase | Free tier sufficient for development and pilot | Nil at project scale |
| Development hardware | Existing personal workstation | Nil (sunk) |
| Developer effort | Academic project work | Nil (academic) |
| **Total direct cost** | | **Nil** |

Because every component is openly licensed and the managed backend free tier accommodates development and pilot workloads, the project incurs no direct monetary cost. Production deployment at scale would introduce hosting costs, principally for the CPU or GPU capacity required by inference. The project is **economically feasible**.

### 3.5.3 Operational Feasibility

The system requires only skills its users already possess: photographing with a mobile device, completing a form, and exchanging messages. The most technically demanding action — extracting a name and number from a document — is automated by OCR, and its output remains user-correctable. Bilingual presentation removes a material adoption barrier. Administrative overhead is limited to database provisioning and service operation. The project is **operationally feasible**.

### 3.5.4 Schedule Feasibility

**Table 3.4 — Project schedule**

| Phase | Activities | Duration |
|---|---|---|
| 1 | Requirement analysis and technology evaluation | 2 weeks |
| 2 | Database schema design and Supabase provisioning | 1 week |
| 3 | Backend scaffolding, authentication, routing | 2 weeks |
| 4 | Report submission, storage integration, repositories | 3 weeks |
| 5 | AI integration (face, OCR, semantic embedding) | 3 weeks |
| 6 | Matching engine and event-driven notification | 2 weeks |
| 7 | Chat subsystem and real-time integration | 2 weeks |
| 8 | Flutter client construction and integration | 4 weeks |
| 9 | Verification, defect resolution, documentation | 3 weeks |
| | **Total** | **22 weeks** |

The schedule fits within a standard two-semester final-year allocation. The project is **schedule-feasible**.

### 3.5.5 Legal and Ethical Feasibility

The system processes biometric data (facial embeddings) and personally identifying information, which imposes ethical obligations addressed by design:

- **Purpose limitation.** Embeddings are used exclusively for match scoring within the system and are never returned to clients or exported.
- **Consent.** Users submit their own reports voluntarily; no data is acquired covertly.
- **Data minimization.** Only attributes materially contributing to matching are collected.
- **Disclosure control.** Contact details are withheld until both parties confirm a match.
- **Non-assertion.** The system presents matches as *probable* correspondences requiring human verification, and never asserts identity. This is essential: an automated identity assertion carries significant potential for harm if incorrect.
- **Right to withdraw.** Users may delete their reports, removing them from all listings and from future matching.

Deployment beyond an academic context would require review against the applicable data-protection regime. Within the scope of an academic prototype operating on voluntarily submitted data, the project is assessed as **legally and ethically feasible**.

## 3.6 Use Case Analysis

### 3.6.1 Actors

| Actor | Description |
|---|---|
| **Guest** | Unauthenticated visitor; may register or authenticate only |
| **Registered User** | Authenticated participant; principal system actor |
| **Matching Engine** | Internal automated actor; performs scoring and match creation |
| **Notification Service** | Internal automated actor; generates notifications in response to events |
| **Supabase Platform** | External system providing authentication, persistence, storage, and real-time transport |

### 3.6.2 Use Case Diagram (Textual Representation)

```
                         ┌──────────────────────────────────────────┐
                         │            FINDER SYSTEM                 │
                         │                                          │
   ┌───────┐             │   UC-01 Register                         │
   │ Guest │─────────────┼──▶ UC-02 Log In                          │
   └───────┘             │                                          │
                         │   UC-03 Submit Person Report             │
   ┌────────────┐        │   UC-04 Submit Document Report           │
   │ Registered │────────┼──▶ UC-05 Extract Document Fields (OCR)   │
   │    User    │        │   UC-06 Browse Feed                      │
   └────────────┘        │   UC-07 Search Reports                   │
         │               │   UC-08 View Notifications               │
         │               │   UC-09 View Match Detail                │
         ├───────────────┼──▶ UC-10 Confirm / Decline Match         │
         │               │   UC-11 Start Chat                       │
         │               │   UC-12 Exchange Messages                │
         │               │   UC-13 Manage Profile                   │
         └───────────────┼──▶ UC-14 Delete Own Report               │
                         │                                          │
   ┌──────────────┐      │   UC-15 Compute Match Scores  ◀──────────┼── triggered by UC-03/04
   │   Matching   │──────┼──▶ UC-16 Persist Match                   │
   │    Engine    │      │                                          │
   └──────────────┘      │                                          │
   ┌──────────────┐      │   UC-17 Generate Notification ◀──────────┼── triggered by UC-16
   │ Notification │──────┤                                          │
   │   Service    │      │                                          │
   └──────────────┘      └──────────────────────────────────────────┘
```

### 3.6.3 Detailed Use Case Specifications

**UC-03 — Submit Lost Person Report**

| Field | Content |
|---|---|
| **Identifier** | UC-03 |
| **Actor** | Registered User |
| **Precondition** | User is authenticated; a photograph is available |
| **Postcondition** | Report persisted with facial embedding; background matching initiated |
| **Main flow** | 1. User selects "Report Lost Person". 2. User completes name, age, gender, division, district, contact number, description, last-seen date. 3. User attaches a photograph. 4. User submits. 5. System validates all fields. 6. System uploads the image to object storage. 7. System generates a facial embedding in a worker thread. 8. System persists the report. 9. System returns HTTP 201 with the created record. 10. System schedules background matching. |
| **Alternative A1** | Validation fails → system returns HTTP 422 with field-level detail; user corrects and resubmits. |
| **Alternative A2** | No face detected in the photograph → a neutral embedding is stored; the report is persisted and matching proceeds using non-facial components. |
| **Alternative A3** | Storage upload fails → HTTP 500 with an upload error; no partial record is created. |
| **Exception E1** | Session expired → HTTP 401; client redirects to authentication. |

**UC-05 — Extract Document Fields via OCR**

| Field | Content |
|---|---|
| **Identifier** | UC-05 |
| **Actor** | Registered User |
| **Precondition** | User is on the document report form with a photograph attached |
| **Postcondition** | Recognized fields populate the form |
| **Main flow** | 1. User taps "AI Auto-fill Form". 2. Client transmits the image as multipart data. 3. Server validates format and size. 4. Server preprocesses the image. 5. OCR engine performs recognition. 6. Server applies pattern rules to isolate owner name and document number. 7. Server returns recognized fields, missing fields, and warnings. 8. Client populates the form and reports outcome. |
| **Alternative A1** | Partial recognition → recognized fields populate; missing fields are listed for manual entry. |
| **Alternative A2** | No text detected → HTTP 404 with an explanatory message; user proceeds manually. |
| **Alternative A3** | Low confidence → fields populate accompanied by a verification warning. |
| **Exception E1** | Unsupported media type → HTTP 422. |

**UC-15/16 — Compute and Persist Match**

| Field | Content |
|---|---|
| **Identifier** | UC-15 / UC-16 |
| **Actor** | Matching Engine (automated) |
| **Trigger** | Creation or material update of a report |
| **Precondition** | Source report persisted with its embedding |
| **Postcondition** | Qualifying matches persisted; `match_created` event emitted |
| **Main flow** | 1. Engine acquires a job lock keyed by report identifier. 2. Engine loads the source report. 3. Engine retrieves opposite-type candidates pre-filtered by division, bounded by the configured maximum. 4. Engine parses each stored vector. 5. For each candidate, engine computes facial, semantic, geographic, age, and gender similarity. 6. Engine combines components under configured weights. 7. Engine discards results below threshold and ranks the remainder. 8. Engine upserts each qualifying match with its component breakdown. 9. Engine emits `match_created`. 10. Engine releases the job lock. |
| **Alternative A1** | No candidates → engine logs and terminates without effect. |
| **Alternative A2** | An identical pair already exists → upsert updates the existing record rather than duplicating. |
| **Exception E1** | Execution exceeds the configured timeout → task cancelled and logged; the submission itself is unaffected. |

**UC-11 — Start Chat**

| Field | Content |
|---|---|
| **Identifier** | UC-11 |
| **Actor** | Registered User |
| **Precondition** | A match exists with status *confirmed*; user is a participant |
| **Postcondition** | Conversation exists; chat screen presented |
| **Main flow** | 1. User taps "Start Chat" on a confirmed match. 2. Client transmits match and notification identifiers. 3. Server validates that the notification belongs to the requester and references the stated match. 4. Server loads the match and verifies status. 5. Server resolves both participants from the underlying report authors. 6. Server verifies the requester is a participant. 7. Server returns an existing conversation or creates a new one. 8. Client opens the chat screen and subscribes to real-time updates. |
| **Alternative A1** | Conversation already exists → existing record returned (idempotent). |
| **Exception E1** | Status not confirmed → HTTP 400 stating the current status. |
| **Exception E2** | Requester is not a participant → HTTP 403. |

## 3.7 Summary

This chapter established forty functional and twenty-three non-functional requirements, demonstrated feasibility across technical, economic, operational, schedule, and legal-ethical dimensions, and modelled principal system behaviours as use cases. A notable outcome of the analysis is that two requirements — NFR-04 (non-blocking inference) and NFR-12 (graceful degradation on model failure) — arise directly from the decision to integrate machine learning into an interactive transactional system, and both materially shaped the design presented in Chapter 4.

---
---

# CHAPTER 4 — SYSTEM DESIGN

## 4.1 Introduction

This chapter presents the design of the system: its overall architecture, the database schema and entity relationships, the decomposition into modules, the API surface, and the two most consequential process flows — authentication and AI matching. Design decisions are stated together with their rationale, since the reasoning is frequently more instructive than the outcome.

## 4.2 Overall Architecture

The system adopts a three-tier architecture augmented by a managed backend platform.

```
┌───────────────────────────────────────────────────────────────────────┐
│  PRESENTATION TIER — Flutter Client (Android / iOS / Web)             │
│                                                                       │
│   Screens ──▶ Riverpod Providers ──▶ Repositories ──▶ Dio HTTP Client │
│                        │                                              │
│                        └──▶ Supabase SDK (Auth + Realtime)            │
└───────────────────────┬──────────────────────────┬────────────────────┘
                        │ HTTPS/JSON (Bearer JWT)  │ WebSocket
                        ▼                          │
┌───────────────────────────────────────────────┐  │
│  APPLICATION TIER — FastAPI                   │  │
│                                               │  │
│  Middleware:  CORS → Error → Logging → Auth   │  │
│       │                                       │  │
│  API Layer      (routers, DTO validation)     │  │
│       │                                       │  │
│  Service Layer  (business orchestration)      │  │
│       │                          │            │  │
│  Repository Layer          AI Engine Layer    │  │
│  (data access only)        (face/OCR/text)    │  │
│       │                                       │  │
│  Cross-cutting: DI · Event Bus · Job Manager  │  │
└───────┬───────────────────────────────────────┘  │
        │ PostgREST / Storage API                  │
        ▼                                          ▼
┌───────────────────────────────────────────────────────────────────────┐
│  DATA TIER — Supabase                                                 │
│   PostgreSQL + pgvector  ·  GoTrue Auth  ·  Object Storage  ·  Realtime│
└───────────────────────────────────────────────────────────────────────┘
```

### 4.2.1 Architectural Principles

**Clean Architecture with inward dependencies.** Dependencies point from outer layers toward inner ones. Routers depend on services; services depend on repository and engine abstractions; neither services nor repositories depend on FastAPI. Consequently, business logic may be exercised in tests without an HTTP server, and the transport layer could be replaced without disturbing the domain.

**Repository Pattern.** Every table is accessed exclusively through a dedicated repository exposing intention-revealing operations (`create`, `get_by_id`, `get_all`, `update`, `soft_delete`, `get_matching_candidates`). Repositories contain no business rules; services contain no database queries. This separation was enforced throughout and is the primary reason the schema defects discovered during verification (Chapter 6) were correctable at a single point each.

**Explicit Service Layer.** Services orchestrate multi-step workflows spanning several collaborators. `PostService.create_lost_report`, for example, sequences validation, storage upload, embedding generation, and persistence, translating low-level failures into domain exceptions.

**Dependency Injection.** FastAPI's `Depends` mechanism supplies collaborators to routers, which assemble and inject service graphs. No component constructs its own dependencies, permitting substitution with test doubles.

**Engine abstraction for machine learning.** Model inference is confined behind `FaceEngine`, `DescriptionEngine`, and `OCREngine`. Services depend on these interfaces, not on DeepFace or EasyOCR. Model substitution therefore affects one class each.

### 4.2.2 Rationale for Key Decisions

| Decision | Alternative Considered | Rationale |
|---|---|---|
| Embeddings stored in PostgreSQL via `pgvector` | Dedicated vector database | Single data store; transactional consistency; adequate performance at project scale |
| Matching executed as a background task | Synchronous within the request | Embedding and scoring require seconds; synchronous execution would render submission unusable |
| Weighted linear fusion | Trained classifier | Interpretable, tunable without labelled data, and degrades predictably when a component is unavailable |
| Internal event bus | Direct service invocation | Decouples match creation from notification generation; additional subscribers require no change to the matching code |
| Consent-gated chat | Immediate contact disclosure | Fulfils privacy requirement NFR-10 |
| Managed platform (Supabase) | Self-hosted PostgreSQL, auth, storage | Reduces operational burden; provides real-time transport without additional infrastructure |

## 4.3 Database Design

### 4.3.1 Schema Overview

The schema comprises eight principal relations. Person reports of both types share a single `posts` relation discriminated by a `type` attribute; this reflects their identical attribute structure and permits matching to query one relation with a type predicate rather than performing a union.

**Table 4.1 — `users`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK, FK → `auth.users` | Identity provider subject |
| `uid` | text | UNIQUE, NOT NULL | External identifier |
| `email` | text | NOT NULL | Contact email |
| `fullName` | text | | Display name |
| `phoneNumber` | text | | Contact number |
| `district` | text | | Home district |
| `profileImageUrl` | text | | Avatar URL |
| `createdAt` | timestamptz | NOT NULL, default now() | Registration time |

**Table 4.2 — `posts` (person reports)**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK, default gen_random_uuid() | Report identifier |
| `type` | text | NOT NULL | `lost` or `found` |
| `name` | text | NOT NULL | Person's name |
| `age` | text | | Age as reported |
| `gender` | text | | Gender |
| `location` | text | NOT NULL | "Division, District" |
| `phone` | text | | Contact number |
| `description` | text | | Free-text description |
| `imageUrl` | text | | Storage URL |
| `authorId` | uuid | FK → `auth.users`, NOT NULL | Submitting user |
| `face_embedding` | vector(512) | | ArcFace embedding |
| `nlp_keywords` | text[] | | Reserved for keyword extraction |
| `ai_processed` | boolean | default false | Processing flag |
| `status` | text | default 'published' | Lifecycle state |
| `deleted_at` | timestamptz | | Soft-deletion timestamp |
| `createdAt` | timestamptz | NOT NULL, default now() | Submission time |

**Table 4.3 — `documents`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Report identifier |
| `type` | text | NOT NULL | `lost` or `found` |
| `doc_type` | text | NOT NULL | NID, passport, etc. |
| `owner_name` | text | | Name printed on the document |
| `doc_number` | text | | Document identifier |
| `location` | text | NOT NULL | Place of loss or recovery |
| `phone`, `description`, `imageUrl` | text | | Contact, narrative, image |
| `authorId` | uuid | FK → `auth.users`, NOT NULL | Submitting user |
| `nlp_keywords` | text[] | | Keyword vector |
| `status`, `deleted_at`, `createdAt` | | | Lifecycle attributes |

**Table 4.4 — `person_matches`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Match identifier |
| `lost_post_id` | uuid | FK → `posts`, NOT NULL | Lost side |
| `found_post_id` | uuid | FK → `posts`, NOT NULL | Found side |
| `similarity_score` | float | NOT NULL, default 0 | Composite score (0–1) |
| `final_score` | float | NOT NULL, default 0 | Composite score, ranking copy |
| `confidence_level` | text | default 'Low' | High / Medium / Low |
| `matched_fields` | jsonb | default '{}' | Per-component breakdown |
| `status` | text | default 'pending' | pending / confirmed / rejected |
| `matched_at`, `confirmed_at`, `rejected_at` | timestamptz | | Lifecycle timestamps |
| | | UNIQUE(`lost_post_id`,`found_post_id`) | Prevents duplicates |

**Table 4.5 — `document_matches`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Match identifier |
| `doc_id_1`, `doc_id_2` | uuid | FK → `documents`, NOT NULL | Lost and found sides |
| `user_id_1`, `user_id_2` | uuid | FK → `auth.users` | Participants |
| `match_score` | float | NOT NULL | Composite score |
| `nlp_similarity` | float | | Lexical component |
| `status` | text | default 'pending' | Lifecycle state |
| | | UNIQUE(`doc_id_1`,`doc_id_2`) | Prevents duplicates |

**Table 4.6 — `notifications`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Notification identifier |
| `user_id` | uuid | FK → `auth.users`, NOT NULL | Recipient |
| `title`, `body` | text | NOT NULL | Presentation content |
| `data` | jsonb | | Structured payload (scores, identifiers) |
| `is_read` | boolean | default false | Read state |
| `notification_type` | text | | match_found / match_confirmed / … |
| `match_id` | uuid | | Associated match |
| `match_type` | text | | person / document |
| `createdAt` | timestamptz | NOT NULL | Creation time |
| | | UNIQUE(`user_id`,`match_id`,`notification_type`) | Idempotency for upsert |

**Table 4.7 — `conversations`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Conversation identifier |
| `match_id` | uuid | NOT NULL, UNIQUE | Originating match (one per match) |
| `user_one`, `user_two` | uuid | FK → `users`, ON DELETE CASCADE | Participants |
| `created_at`, `updated_at` | timestamptz | NOT NULL | Lifecycle; `updated_at` orders the list |

**Table 4.8 — `messages`**

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | uuid | PK | Message identifier |
| `conversation_id` | uuid | FK → `conversations`, ON DELETE CASCADE | Parent conversation |
| `sender_id` | uuid | FK → `users`, ON DELETE CASCADE | Author |
| `message_type` | text | NOT NULL, default 'TEXT' | TEXT or IMAGE |
| `message`, `image_url` | text | | Payload |
| `is_read` | boolean | NOT NULL, default false | Read state |
| `created_at`, `updated_at` | timestamptz | NOT NULL | Lifecycle |

### 4.3.2 ER Diagram Explanation

```
   ┌──────────┐
   │  users   │
   └────┬─────┘
        │ 1
        ├──────────────< N ┌──────────┐
        │                  │  posts   │
        │                  └────┬─────┘
        │                       │ participates in (2 roles)
        │                       ▼
        │              ┌─────────────────┐
        │              │ person_matches  │
        │              └────────┬────────┘
        │                       │ 1 : 1
        │                       ▼
        │              ┌─────────────────┐         ┌───────────┐
        ├──────< N ────│  conversations  │──1 : N──│ messages  │
        │              └─────────────────┘         └───────────┘
        │
        ├──────────────< N ┌────────────┐
        │                  │ documents  │──┐
        │                  └────────────┘  │ participates in (2 roles)
        │                                  ▼
        │                        ┌──────────────────┐
        │                        │ document_matches │
        │                        └──────────────────┘
        │
        └──────────────< N ┌────────────────┐
                           │ notifications  │
                           └────────────────┘
```

The relationships are interpreted as follows.

**users → posts (one-to-many).** A user authors many reports; each report has exactly one author, recorded in `authorId`. This attribute is the sole basis for ownership authorization and for resolving match participants.

**posts → person_matches (two one-to-many relationships).** A match references two reports through distinct roles, `lost_post_id` and `found_post_id`. A single report may therefore participate in many matches — a lost report may correspond to several candidate found reports. The composite uniqueness constraint on the pair guarantees that repeated matching runs update rather than duplicate an existing correspondence.

**person_matches → conversations (one-to-one).** The `UNIQUE(match_id)` constraint on `conversations` enforces that a match yields at most one conversation, making chat initiation idempotent: a repeated request returns the existing conversation.

**conversations → messages (one-to-many).** Messages cascade on conversation deletion, preventing orphaned records.

**users → notifications (one-to-many).** Each notification targets exactly one recipient. The composite uniqueness constraint over recipient, match, and type provides the conflict target for an idempotent upsert, so that repeated matching cannot generate duplicate alerts.

**documents → document_matches.** Structurally parallel to person matching, but participants are denormalized onto the match record because document correspondence does not require the author indirection used for persons.

**Design note on the shared `posts` relation.** Lost and found person reports occupy one relation discriminated by `type`. The alternative — separate `lost_reports` and `found_reports` relations — would have required either a union view or duplicated repository logic for every query. The single-relation design permits `LostRepository` and `FoundRepository` to differ only in the constant supplied to their type predicate, and allows the matching engine to retrieve candidates through a single indexed query.

## 4.4 Module Design

### 4.4.1 Backend Module Decomposition

| Module | Responsibility | Principal Components |
|---|---|---|
| `app/api` | HTTP transport: request binding, validation, response envelopes | `lost`, `found`, `document_post`, `document`, `match`, `notification`, `health` |
| `app/routers` | Real-time chat transport | `chat` |
| `app/services` | Business orchestration | `PostService`, `MatchService`, `NotificationService`, `ChatService`, `OCRService`, `StorageService` |
| `app/repositories` | Data access | `LostRepository`, `FoundRepository`, `DocumentRepository`, `MatchRepository`, `NotificationRepository`, `ChatRepository`, `ProfileRepository` |
| `app/ai` | Model inference | `FaceEngine`, `DescriptionEngine`, `OCREngine`, `MatchingEngine`, `ModelLoader` |
| `app/core` | Cross-cutting concerns | settings, security, logging, exceptions, exception handlers, event bus, job manager, database |
| `app/schemas` | Data transfer contracts | Pydantic models for each domain |
| `app/middlewares` | Request pipeline | authentication, logging, error handling |
| `app/dependencies` | Dependency injection | `get_supabase`, `get_current_user_id`, pagination |

### 4.4.2 Client Module Decomposition

| Module | Responsibility |
|---|---|
| `features/auth` | Registration, authentication, profile, personal report history |
| `features/post` | Report submission forms for persons and documents; OCR invocation |
| `features/feed` | Unified feed, notifications, match detail, connect screen |
| `features/chat` | Conversation list and message thread |
| `features/search` | Keyword and filter search |
| `core/network` | Dio client, interceptors, API constants |
| `core/localization` | Bilingual string resources and locale control |
| `theme` | Presentation tokens and theme control |

### 4.4.3 Layer Interaction Example

The following sequence illustrates layer collaboration for lost-report submission:

```
Client                Router            Service           Repository        Supabase
  │                     │                  │                   │                │
  ├─ POST /lost/ ──────▶│                  │                   │                │
  │                     ├─ authenticate ──▶│                   │                │
  │                     ├─ create_lost_report ─▶               │                │
  │                     │                  ├─ validate         │                │
  │                     │                  ├─ upload_file ─────┼───────────────▶│
  │                     │                  │◀── public URL ────┼────────────────┤
  │                     │                  ├─ to_thread(face)  │                │
  │                     │                  ├─ create ─────────▶│                │
  │                     │                  │                   ├─ INSERT ──────▶│
  │                     │                  │◀── record ────────┤                │
  │◀── 201 Created ─────┤◀── mapped DTO ───┤                   │                │
  │                     │                                                       │
  │                     └─ background: find_matches_for_person ─────────────────▶
```

## 4.5 API Architecture

### 4.5.1 Design Conventions

All domain endpoints are namespaced under `/api/v1`. Successful responses share a uniform envelope:

```json
{ "success": true, "message": "…", "data": { } }
```

and failures share:

```json
{ "success": false, "error": { "type": "…", "message": "…", "detail": { } } }
```

This uniformity permits a single client-side interceptor to extract error messages irrespective of the endpoint that produced them.

### 4.5.2 Endpoint Catalogue

**Table 4.9 — API endpoints**

| Method | Path | Purpose | Auth |
|---|---|---|---|
| GET | `/health` | Liveness probe | No |
| POST | `/api/v1/lost/` | Create lost person report | Yes |
| GET | `/api/v1/lost/` | List lost person reports (paginated, filterable) | Yes |
| GET | `/api/v1/lost/{id}` | Retrieve a lost report | Yes |
| PUT | `/api/v1/lost/{id}` | Update own lost report | Yes (owner) |
| DELETE | `/api/v1/lost/{id}` | Soft-delete own lost report | Yes (owner) |
| POST | `/api/v1/found/` | Create found person report | Yes |
| GET | `/api/v1/found/` | List found person reports | Yes |
| GET | `/api/v1/found/{id}` | Retrieve a found report | Yes |
| PUT | `/api/v1/found/{id}` | Update own found report | Yes (owner) |
| DELETE | `/api/v1/found/{id}` | Soft-delete own found report | Yes (owner) |
| POST | `/api/v1/documents/lost` | Create lost document report | Yes |
| POST | `/api/v1/documents/found` | Create found document report | Yes |
| GET | `/api/v1/documents/lost` | List lost documents | Yes |
| GET | `/api/v1/documents/found` | List found documents | Yes |
| DELETE | `/api/v1/documents/{id}` | Delete own document report | Yes (owner) |
| POST | `/api/v1/document/extract` | Extract fields from a document image | Yes |
| POST | `/api/ocr/extract` | Alias of the above (client compatibility) | Yes |
| GET | `/api/v1/match/{id}` | Retrieve full match detail | Yes (participant) |
| POST | `/api/v1/match/confirm/{id}` | Confirm or decline a match | Yes (participant) |
| GET | `/api/v1/notification/` | List notifications | Yes |
| GET | `/api/v1/notification/unread-count` | Unread count | Yes |
| PUT | `/api/v1/notification/{id}/read` | Mark one as read | Yes (owner) |
| PUT | `/api/v1/notification/read-all` | Mark all as read | Yes |
| DELETE | `/api/v1/notification/{id}` | Delete a notification | Yes (owner) |
| POST | `/api/v1/chat/start` | Create or retrieve a conversation | Yes (participant) |
| GET | `/api/v1/chat/conversations` | List conversations | Yes |
| GET | `/api/v1/chat/{id}/messages` | Retrieve messages (paginated) | Yes (participant) |
| POST | `/api/v1/chat/{id}/messages` | Send a message | Yes (participant) |
| PUT | `/api/v1/chat/{id}/read` | Mark conversation read | Yes (participant) |
| GET | `/api/v1/chat/unread-count` | Aggregate unread messages | Yes |

### 4.5.3 Middleware Pipeline

Middleware is registered such that execution proceeds outermost-first:

```
Request ─▶ CORS ─▶ ErrorHandler ─▶ RequestLogging ─▶ Authentication ─▶ Router
Response ◀─────────────────────────────────────────────────────────────────┘
```

CORS is outermost so that preflight requests are answered before any other processing. Authentication is innermost so that only requests reaching a route incur token verification; public paths and `OPTIONS` requests bypass it.

## 4.6 Authentication Flow

Authentication is delegated to the Supabase GoTrue provider; the application server verifies but never issues tokens.

```
┌────────┐                ┌──────────┐              ┌─────────┐        ┌──────────┐
│ Client │                │ Supabase │              │ FastAPI │        │ Postgres │
└───┬────┘                └────┬─────┘              └────┬────┘        └────┬─────┘
    │  signUp(email, pwd)      │                         │                  │
    ├─────────────────────────▶│                         │                  │
    │  session + JWT           │                         │                  │
    │◀─────────────────────────┤                         │                  │
    │  INSERT profile row      │                         │                  │
    ├─────────────────────────▶│────────────────────────────────────────────▶│
    │                          │                         │                  │
    │  API request + Bearer    │                         │                  │
    ├──────────────────────────┼────────────────────────▶│                  │
    │                          │  verify token           │                  │
    │                          │◀────────────────────────┤                  │
    │                          │  subject, email, role   │                  │
    │                          ├────────────────────────▶│                  │
    │                          │            request.state.user set          │
    │                          │                         ├─────────────────▶│
    │  200 + envelope          │                         │                  │
    │◀─────────────────────────┼─────────────────────────┤                  │
```

**Step detail.**

1. The client authenticates directly with the identity provider, receiving an access token and refresh token; the SDK persists the session and refreshes it transparently.
2. On registration the client additionally inserts a profile row associating the authenticated subject with display attributes.
3. Every outbound API request passes through a Dio interceptor that attaches `Authorization: Bearer <token>`.
4. `AuthMiddleware` intercepts the request, permits public paths and preflight requests, and otherwise extracts and verifies the token against the identity provider.
5. On success an `AuthenticatedUser` is attached to the request state; the `get_current_user_id` dependency exposes the subject to route handlers.
6. On failure the middleware short-circuits with HTTP 401 in the standard error envelope.

**Security properties.** The server never accepts an unverified token, and no code path decodes a token without signature validation. Authorization is enforced separately from authentication: possessing a valid token establishes identity only, and every mutating endpoint independently verifies that the authenticated subject owns the target resource.

## 4.7 AI Matching Flow

The matching pipeline is the analytical core of the system.

```
 Report submitted
        │
        ▼
 ┌──────────────────────────────┐
 │ 1. Acquire job lock          │  prevents duplicate concurrent runs
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 2. Load source report        │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 3. Retrieve candidates       │  opposite type · same division
 │    (bounded by MAX)          │  · not soft-deleted
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 4. Parse stored vectors      │  pgvector string → float array
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 5. Score each candidate (worker thread)                      │
 │                                                              │
 │    face        = cosine(e_src, e_cand)          weight 0.50  │
 │    description = cosine(SBERT(d_src), SBERT(d_cand))   0.20  │
 │    location    = 1.0 same div+dist / 0.5 same div       0.15 │
 │    age         = tiered by |Δ years|                    0.10 │
 │    gender      = 1.0 if equal else 0.0                  0.05 │
 │                                                              │
 │    score = Σ (weight_i × component_i)                        │
 └──────────────┬───────────────────────────────────────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 6. Filter below threshold    │
 │    Rank remaining descending │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 7. Upsert match + breakdown  │  idempotent on (lost, found)
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 8. Emit `match_created`      │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ 9. Notify both participants  │  deduplicated upsert
 └──────────────────────────────┘
```

### 4.7.1 The Scoring Function

The composite score is a weighted linear combination:

**S = 0.50·F + 0.20·D + 0.15·L + 0.10·A + 0.05·G**

where each component lies in [0, 1] and the weights sum to unity. The weight vector is validated at construction: a configuration whose weights do not sum to 1.0 raises an error rather than silently producing distorted scores.

**Facial component (F).** Cosine similarity between 512-dimensional ArcFace embeddings, clamped to [0, 1]. Negative similarity indicates opposition rather than partial resemblance and is therefore treated as zero. Missing embeddings, dimensional mismatch, and all-zero vectors each yield 0.0, ensuring a single defective record cannot disrupt a batch.

**Description component (D).** Cosine similarity between multilingual sentence embeddings of the normalized descriptions. Normalization applies Unicode NFC composition, case folding, whitespace collapsing, and removal of characters outside the alphanumeric and common-punctuation classes, with Unicode-aware matching so that Bangla characters are preserved.

**Location component (L).** A tiered function: 1.0 for identical division and district, 0.5 for identical division only, 0.0 otherwise. Discrete tiers are used in preference to a distance metric because geodetic coordinates are not collected and administrative units are the granularity at which users actually report.

**Age component (A).** A tiered function of absolute difference: 1.0 at zero difference, 0.8 within two years, 0.6 within five, 0.4 within ten, and 0.0 beyond. The tiers acknowledge that reported ages are frequently estimates, particularly for found persons.

**Gender component (G).** Binary equality after case normalization.

### 4.7.2 Interpretation and Thresholds

The composite score maps to a categorical confidence level for presentation:

| Score (0–1) | Level |
|---|---|
| ≥ 0.90 | Excellent Match |
| 0.80 – 0.89 | High Match |
| 0.70 – 0.79 | Possible Match |
| 0.60 – 0.69 | Weak Match |
| < 0.60 | No Match |

The persistence threshold is configurable (`PERSON_MATCH_THRESHOLD`, default 0.4). Matches below it are neither stored nor notified. The threshold is deliberately permissive relative to the presentation categories, on the reasoning that a false positive costs a user one dismissal, whereas a false negative may cost a reunion. Human confirmation is the safeguard that makes this asymmetry acceptable.

### 4.7.3 Graceful Degradation

A property of linear fusion is that unavailable components contribute zero rather than invalidating the computation. If facial evidence is absent — no face detected, or the recognition framework unavailable — the remaining components can still reach 0.50, so a strong non-facial correspondence remains discoverable. Conversely, if the semantic model is unavailable, facial and demographic agreement can reach 0.80. This behaviour was verified experimentally during testing and is a direct consequence of design decisions recorded in §4.2.2.

### 4.7.4 Concurrency and Resource Control

Three mechanisms bound the cost of matching:

1. **Job deduplication.** A thread-safe in-process registry admits only one matching run per report identifier; concurrent triggers are discarded rather than queued.
2. **Candidate bounding.** The candidate set is capped by `MATCHING_MAX_CANDIDATES` and pre-filtered by division, so cost does not grow linearly with total corpus size.
3. **Worker-thread execution with timeout.** Inference executes via `asyncio.to_thread` under a module-level lock that serializes model access, and the whole run is bounded by `MATCHING_TASK_TIMEOUT`. The event loop therefore remains responsive throughout.

## 4.8 Summary

This chapter presented a layered architecture in which transport, orchestration, persistence, and inference occupy distinct layers with inward dependencies; a normalized schema with native vector support and integrity constraints that render duplicate matches and duplicate notifications structurally impossible; a uniform, versioned API; a delegated authentication model with independent ownership authorization; and a multi-modal matching pipeline designed for interpretability, bounded cost, and graceful degradation. Chapter 5 describes the realization of this design.

---
---

# CHAPTER 5 — IMPLEMENTATION

## 5.1 Introduction

This chapter describes the realization of the design presented in Chapter 4. It is organized by subsystem, and for each subsystem states the implementation approach, the significant technical decisions, and the difficulties encountered together with their resolution. Emphasis is placed on decisions whose rationale is not evident from the resulting code, since these constitute the transferable engineering contribution of the work.

## 5.2 Development Environment

**Table 5.1 — Development environment**

| Element | Specification |
|---|---|
| Backend language | Python 3.11 |
| Backend framework | FastAPI with Uvicorn (ASGI) |
| Client framework | Flutter (Dart), targeting Android, iOS, and web |
| Database | PostgreSQL 15 with `pgvector`, hosted on Supabase |
| Authentication | Supabase GoTrue (JWT) |
| Object storage | Supabase Storage, bucket `finder-images` |
| Real-time transport | Supabase Realtime (WebSocket over PostgreSQL logical replication) |
| Face recognition | DeepFace framework, ArcFace model (512-d) |
| Optical recognition | EasyOCR, Bangla and English models |
| Semantic embedding | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Client HTTP | Dio with request/response interceptors |
| Client state | Riverpod (providers, notifiers, async notifiers) |
| Containerization | Docker and Docker Compose |
| Version control | Git |

## 5.3 Backend Implementation (FastAPI)

### 5.3.1 Application Startup

The application uses FastAPI's asynchronous lifespan context to perform initialization before serving traffic. Four operations occur in sequence: the database client is initialized; the OCR reader is loaded; the semantic embedding model is loaded; and event subscribers are registered.

The decision to load models during startup rather than lazily on first use warrants explanation, as it was reached only after observing a failure. In the initial implementation the semantic model was loaded lazily inside the matching background task. Because that task executes under a timeout, and because first use requires downloading approximately 471 MB of model weights, the very first matching operation on a fresh deployment was consistently cancelled mid-download. The match was silently lost and no notification was produced. Relocating model loading to startup decouples the one-time download cost from the per-task timeout, so that by the time any report is submitted, inference is immediately available. Both loads are dispatched through `asyncio.to_thread` so that the event loop is not blocked, and the semantic load is wrapped defensively such that a failure to reach the model repository degrades matching rather than preventing the service from starting.

### 5.3.2 Middleware Pipeline

Four middleware components are registered. Registration order is significant in Starlette: the last registered executes first. CORS is therefore registered last so that preflight requests are answered before authentication is attempted. Authentication permits public paths and `OPTIONS` requests to pass, extracts the bearer token from the `Authorization` header, verifies it against the identity provider, and attaches the resulting principal to the request state. Request logging records method, path, status, and elapsed duration for every request — a facility that proved indispensable during verification, since it made the latency of each operation directly observable.

### 5.3.3 Dependency Injection

FastAPI's `Depends` mechanism supplies collaborators. Two dependencies are foundational: `get_supabase` yields a database client and raises a service-unavailable condition when the database is not initialized; `get_current_user_id` extracts the authenticated subject from the request state. Routers compose service graphs from these primitives. For example, the lost-report router assembles a `PostService` from a storage service, two AI engines, two repositories, a match service, and a notification service — all constructed from the single injected client. This concentrates object construction in one location per router and keeps services free of any knowledge of how their collaborators are obtained.

### 5.3.4 Error Handling

Domain errors derive from a common base exception, and a registered exception handler maps each subclass to an appropriate HTTP status: record-not-found conditions to 404, invalid identifiers and parameters to 400, duplicate-match conditions to 409, database-connectivity failures to 503, and anything unrecognized to 500. This mapping was introduced during verification after it was observed that every domain error, including simple validation failures, was surfacing to clients as HTTP 500 — a defect that made ordinary user mistakes indistinguishable from server faults.

## 5.4 Client Implementation (Flutter)

### 5.4.1 Structure and State Management

The client is organized feature-first: each feature directory contains its screens, providers, and repository. State is managed with Riverpod. Three provider varieties are used: `Provider` for stateless dependencies such as repositories; `FutureProvider` for one-shot asynchronous reads such as the feed; and `AsyncNotifierProvider` for stateful subsystems requiring live updates, namely notifications and chat.

The feed provider illustrates a resilience pattern adopted throughout. It issues four concurrent requests — lost persons, found persons, lost documents, found documents — each wrapped in an individual failure handler that returns an empty list on error. Consequently the failure of one category degrades the feed partially rather than rendering it entirely unavailable. Results are merged, sorted by recency, and filtered client-side by location and date.

### 5.4.2 HTTP Client and Interceptors

A singleton Dio client is configured with the base URL, timeouts, and two interceptors. The request interceptor attaches the current access token as a bearer credential and sets `Content-Type` for JSON payloads while deliberately deferring to Dio for multipart requests, since manually setting the content type on multipart data omits the boundary parameter and causes server-side parse failure. The error interceptor normalizes the several error shapes the backend may return into a single human-readable message, so that individual screens need not each implement error extraction.

Report submission endpoints are configured with an extended receive timeout of 120 seconds. This accommodates the server-side facial embedding computation, which was measured at 12–28 seconds under normal operation and up to 74 seconds on the first submission following a process restart. Without the extension the client aborted requests that the server subsequently completed successfully, presenting the user with a spurious failure for a report that had in fact been created.

### 5.4.3 Real-Time Integration

Notifications and chat subscribe to PostgreSQL change events through the Supabase real-time channel. Each subscribing notifier implements exponential reconnection with a capped delay and, critically, registers a disposal callback that cancels the timer and removes the channel. Omitting channel removal leaks a WebSocket subscription on every screen entry; this was identified during review and corrected in all four subscribing providers.

The active-chat notifier additionally implements optimistic sending: a provisional message is inserted into local state immediately, then reconciled with the server-assigned record on success or removed on failure. Incoming real-time messages are deduplicated by identifier and filtered to exclude the user's own messages, which have already been rendered optimistically.

## 5.5 Supabase Integration

### 5.5.1 Persistence Access

The backend accesses PostgreSQL through the Supabase Python SDK, which communicates with PostgREST. This provides authenticated, policy-aware access without direct connection management, at the cost of two constraints encountered during implementation.

First, **PostgREST does not perform DDL**. Schema creation must therefore be executed separately, either through the SQL editor or a direct PostgreSQL connection. Idempotent migration scripts were prepared accordingly, together with a standalone setup utility that connects directly and applies them.

Second, **vector columns are serialized as strings**. A `vector(512)` column is returned by PostgREST not as a JSON array but as a string of the form `"[-0.211,0.140,…]"`. The initial implementation passed this value directly to the array constructor, which raised a conversion error, and because that error was caught and logged as a warning, every facial embedding was silently discarded. The consequence was that facial similarity evaluated to zero for every comparison while the system continued to operate and log success. The corrected implementation detects string values and parses them — first as JSON, falling back to delimiter splitting — before array construction. This defect is discussed further in §6.7 as it is the most instructive of those encountered.

### 5.5.2 Object Storage

Images are uploaded to the `finder-images` bucket under keys derived from the report type, author identifier, generated report identifier, and sanitized original filename. Sanitization removes path separators and traversal sequences before the filename participates in key construction. Upload results are returned through a hybrid type that behaves as a URL string for existing callers while exposing bucket, path, size, and content type by key for newer ones — a compatibility measure permitting incremental migration without a coordinated change across all call sites.

### 5.5.3 Row-Level Security

Row-level security is enabled on every relation. Policies permit authenticated users to read published reports, to modify only their own records, and to read only notifications and matches to which they are party. The backend operates with the service role and therefore bypasses these policies; they constitute defence in depth for the client's direct database access (search, profile, and real-time subscriptions), while the backend enforces equivalent constraints in application code. This dual enforcement is deliberate: neither layer is solely relied upon.

## 5.6 Face Recognition Implementation

The `FaceEngine` class encapsulates all facial processing. The DeepFace framework is imported lazily under a lock on first use, so that module import remains inexpensive and the framework's substantial TensorFlow dependency is initialized once. The loaded framework is cached at class level so that per-request engine instances share it.

Embedding extraction decodes the uploaded bytes, invokes representation extraction with the configured model and detector, and returns the resulting 512-dimensional vector. Three defensive behaviours are implemented:

1. **Detector fallback.** If the configured detector backend is unavailable, the operation is retried with a detector guaranteed to be present. This permits configuring a high-accuracy detector without making the deployment fail when its dependencies are absent.
2. **Dimensional validation.** A vector whose length differs from 512 is rejected in favour of a neutral vector, preventing a database write that would violate the column's declared dimensionality.
3. **Universal neutral fallback.** Every failure path — framework unavailable, undecodable image, no face detected, inference error — returns a zero vector rather than raising. Report submission therefore never fails because of the facial pipeline; matching simply proceeds without a facial contribution.

Inference is serialized by a module-level lock. This became necessary when inference was moved to worker threads: without serialization, concurrent submissions would invoke the framework simultaneously, whereas previously the event loop had implicitly serialized them.

## 5.7 OCR Implementation

Document text extraction is implemented as a three-stage pipeline. Preprocessing converts the image to greyscale, applies contrast enhancement and denoising, and rescales to a resolution favourable for recognition. Recognition invokes EasyOCR with the Bangla and English models, yielding text fragments with per-fragment confidence and bounding boxes. Field extraction applies pattern rules to the recognized fragments: document type is inferred from characteristic keywords; the owner name is located by proximity to name labels in either language; and the document number is identified by digit-sequence patterns matching known identifier formats.

The response is deliberately structured as three distinct collections — recognized fields, missing fields, and warnings — rather than a flat result. This reflects the reality that Bangla optical recognition is imperfect: partial success is the common case, and the interface must communicate precisely which fields require manual completion. A low mean confidence produces an explicit verification warning even when all fields are populated. The client applies only non-empty recognized values, leaving user-entered content undisturbed.

The entire pipeline executes in a worker thread. Recognition requires several seconds, and executing it inline would block the event loop for the duration.

## 5.8 Matching Engine Implementation

The matching engine is implemented as a pure computational module with no database access and no framework dependency, receiving fully materialized data and returning ranked results. This isolation makes it directly unit-testable.

Records are normalized into a `PersonData` structure by a conversion function that resolves three representational mismatches between storage and computation:

1. The database stores the person's name in a `name` column while the engine expects `full_name`.
2. The database stores age as text while the engine requires an integer, with implausible values rejected.
3. The database stores location as a combined `"Division, District"` string while the engine scores division and district independently. The conversion splits on the delimiter, treating a single-part value as a division.

The third of these was identified during verification: because the columns the engine expected did not exist, the location component evaluated to zero for every comparison. The split is performed at the service boundary rather than by altering the schema or the engine, keeping both unchanged.

Scoring proceeds as described in §4.7. Component functions are individually total — each returns a defined value for every input including null, empty, and malformed — so that no single defective record can interrupt a batch.

The service layer wraps the engine with operational concerns: job deduplication, geographic candidate pre-filtering, worker-thread dispatch, timeout enforcement, and scale conversion. The engine computes on a 0–100 scale for numerical convenience; the service divides by 100 before persistence so that the database, the API, and the client uniformly express similarity on a 0–1 scale. Establishing this single conversion point resolved a defect in which scores were persisted on one scale, compared against a threshold expressed on another, and multiplied by 100 again for display.

## 5.9 Notification Subsystem

Notifications are generated in response to internal events rather than by direct invocation from the matching code. A lightweight event bus supports subscription and emission; the notification service registers handlers for `match_created` and `match_status_updated` during startup.

The `match_created` handler resolves both participants by querying the authors of the two referenced reports, constructs a metadata payload containing the match identifier, type, score, and component breakdown, and creates a notification for each participant, suppressing the second when both reports share an author. The `match_status_updated` handler notifies the counterparty when a match is confirmed or declined, deliberately excluding the acting user.

Persistence uses an upsert with a conflict target of recipient, match, and type, so that repeated matching runs cannot generate duplicate alerts. This required a corresponding unique index in the database, and the index must not be partial: PostgREST cannot transmit an index predicate, so a partial index is not usable for conflict inference and produces a constraint-matching error. A full unique index is nonetheless safe, because PostgreSQL treats null values as distinct and system notifications carry a null match identifier.

Both handlers wrap their entire body in exception handling. A notification failure must never propagate into the matching task, and matching failure must never affect the submission response.

## 5.10 Chat Subsystem

Conversations are created only through a validated initiation path. The service verifies four conditions in sequence: that the supplied notification exists and belongs to the requester; that it references the stated match; that the match status is confirmed; and that the requester is one of the two participants. Only then is a conversation created or an existing one returned.

Participant resolution differs by match type. Document matches denormalize participant identifiers onto the match record, so resolution is a direct read. Person matches reference only the two reports, so participants are resolved through the reports' author attributes. The initial implementation attempted to read participant columns that exist only on document matches, which evaluated to null for every person match and rejected every legitimate participant. The corrected implementation reads the denormalized columns when present and otherwise resolves through the report authors.

Message delivery combines REST and real-time transport: messages are sent over HTTP and received over the real-time channel. Read state is maintained by marking as read all messages in a conversation not authored by the reader. The unread count aggregates across conversations, counting messages not authored by the requesting user and not yet read.

## 5.11 Search Implementation

Search is executed directly against the database from the client rather than through the application server, since it involves no business logic beyond filtering. Free-text input is sanitized before interpolation into a PostgREST disjunctive filter: delimiter and grouping characters are removed to prevent injection of additional filter clauses, and pattern wildcards are escaped so that a literal character typed by the user is matched literally. Results are bounded by an explicit limit, filtered to exclude soft-deleted records, and merged across the person and document relations before being sorted by recency.

## 5.12 Repository Layer

Seven repositories provide data access, each responsible for exactly one relation and each free of business logic. A consistent internal structure is used: identifier and pagination validation, a centralized error translator converting SDK exceptions into domain exceptions, and the CRUD operations themselves.

Two implementation details merit note. First, soft deletion is implemented by setting a status value and a deletion timestamp, and *every* listing query filters on the null-timestamp condition — a filter that was initially absent from the primary listing methods, causing deleted reports to remain visible. Second, the lost and found repositories share the same underlying relation and differ only in the constant supplied to their type predicate, which keeps the two implementations structurally identical and eliminates a class of divergence defect.

## 5.13 Service Layer

Six services orchestrate business workflows. `PostService` sequences report creation: validate, upload, embed, persist, map. `MatchService` orchestrates matching. `NotificationService` manages notification lifecycle and event handling. `ChatService` governs conversation access. `OCRService` orchestrates the recognition pipeline. `StorageService` manages object storage.

Services translate infrastructure failures into domain exceptions — upload failures, embedding failures, and repository failures each map to a distinct exception type — so that routers can respond appropriately without inspecting SDK error structures.

Response mapping is performed at the service boundary. Mapping functions normalize timestamp key naming for the client, ensure required status attributes are present, convert temporal values to serializable form, and remove the internal facial embedding. The last of these matters both for privacy and for payload size: a 512-element vector rendered as JSON adds several kilobytes per record, and a fifty-record feed page carried several hundred kilobytes of data the client never used.

## 5.14 Configuration Management

Configuration derives from environment variables through a typed settings class with defaults, cached so that the environment is parsed once. Settings encompass application identity, CORS policy, credentials, and AI parameters including model names, detector backend, matching thresholds, candidate bounds, and task timeout. Exposing matching thresholds as configuration permits tuning without code modification — valuable during evaluation, when threshold sensitivity is examined empirically.

## 5.15 Deployment Configuration

The backend is containerized from a slim Python base image with the system libraries required by OpenCV. A build-context exclusion file prevents the local virtual environment — several gigabytes including TensorFlow — from entering the image, and excludes credentials so that secrets are supplied at runtime rather than baked into the image. A compose specification defines the service together with a Redis instance provisioned for future caching.

## 5.16 Summary

Implementation followed the design of Chapter 4 with fidelity, and the layered structure proved its value during verification: each of the defects described in Chapter 6 was localized to a single layer and corrected at a single point. The most significant implementation lessons concerned the boundaries between components rather than the components themselves — the string serialization of vector columns, the scale mismatch between engine and database, the divergence between the engine's expected schema and the actual one, and the interaction between lazy model loading and task timeouts. Each arose at an interface, and each was invisible from within either adjacent component considered alone.

---
---

# CHAPTER 6 — TESTING AND RESULTS

## 6.1 Introduction

This chapter documents the verification of the implemented system. Testing proceeded at three levels — unit, integration, and system — and was supplemented by a structured static analysis of the entire codebase. The chapter presents the strategy, the test cases and their outcomes, the observed performance characteristics, and a catalogue of the defects identified and resolved. The defect catalogue is presented in full rather than selectively, because the nature of the defects encountered is the most instructive outcome of the verification effort.

## 6.2 Testing Strategy

Four complementary techniques were applied.

**Static analysis** examined the codebase systematically, layer by layer, tracing each execution path from client invocation through to database access and back. This technique identified the majority of defects, including several that would have been difficult to isolate at runtime because they failed silently.

**Unit testing** exercised individual components in isolation, principally the matching engine's component-scoring functions, which are pure and therefore directly testable.

**Integration testing** exercised collaborations across layer boundaries: router through service through repository to database, and the full matching pipeline from report creation to notification generation.

**System testing** exercised complete user journeys against a live deployment with a real database, real object storage, and real model inference.

The emphasis on static analysis reflects a practical constraint and a deliberate choice. The constraint was that automated test execution infrastructure was unavailable for part of the verification period. The choice was that several defect classes present in this system — silent exception suppression, schema-code divergence, unit-of-measure mismatch — manifest not as failures but as *plausible incorrect behaviour*, and are consequently more reliably detected by reading than by observing.

## 6.3 Unit Testing

Unit testing targeted the matching engine, whose scoring functions are pure and free of external dependency.

**Table 6.1 — Unit test cases**

| ID | Component | Input | Expected | Result |
|---|---|---|---|---|
| UT-01 | Facial similarity | Two identical embeddings | 1.0 | Pass |
| UT-02 | Facial similarity | Two unrelated embeddings | Low value in [0,1] | Pass |
| UT-03 | Facial similarity | One embedding null | 0.0, no exception | Pass |
| UT-04 | Facial similarity | Mismatched dimensions | 0.0, warning logged | Pass |
| UT-05 | Facial similarity | Zero vector supplied | 0.0 | Pass |
| UT-06 | Location similarity | Same division, same district | 1.0 | Pass |
| UT-07 | Location similarity | Same division, different district | 0.5 | Pass |
| UT-08 | Location similarity | Different divisions | 0.0 | Pass |
| UT-09 | Location similarity | Division absent | 0.0 | Pass |
| UT-10 | Age similarity | Equal ages | 1.0 | Pass |
| UT-11 | Age similarity | Difference of 2 years | 0.8 | Pass |
| UT-12 | Age similarity | Difference of 5 years | 0.6 | Pass |
| UT-13 | Age similarity | Difference of 10 years | 0.4 | Pass |
| UT-14 | Age similarity | Difference of 15 years | 0.0 | Pass |
| UT-15 | Age similarity | Age null | 0.0 | Pass |
| UT-16 | Gender similarity | "Male" vs "male" | 1.0 (case-insensitive) | Pass |
| UT-17 | Gender similarity | "Male" vs "Female" | 0.0 | Pass |
| UT-18 | Text normalization | Mixed case, excess whitespace | Lowercased, collapsed | Pass |
| UT-19 | Text normalization | Bangla input | Characters preserved | Pass |
| UT-20 | Text normalization | Null input | Empty string | Pass |
| UT-21 | Weight validation | Weights summing to 1.0 | Accepted | Pass |
| UT-22 | Weight validation | Weights summing to 0.9 | Error raised | Pass |
| UT-23 | Composite score | All components 1.0 | 1.0 | Pass |
| UT-24 | Composite score | Facial only 1.0, rest 0 | 0.50 | Pass |
| UT-25 | Match level | Score 0.95 | "Excellent Match" | Pass |
| UT-26 | Match level | Score 0.85 | "High Match" | Pass |
| UT-27 | Vector parsing | pgvector string form | Parsed to 512 floats | Pass |
| UT-28 | Vector parsing | JSON array form | Parsed to 512 floats | Pass |
| UT-29 | Vector parsing | Malformed string | 0.0 similarity, no exception | Pass |
| UT-30 | Location split | "Barisal, Jhalokati" | division/district separated | Pass |

Test case UT-24 is of particular interest: it verifies the graceful-degradation property described in §4.7.3, confirming that facial evidence alone produces 0.50 — above the 0.4 persistence threshold — so that a genuine facial correspondence is surfaced even when all other signals are absent.

## 6.4 Integration Testing

**Table 6.2 — Integration test cases**

| ID | Integration Path | Scenario | Expected | Result |
|---|---|---|---|---|
| IT-01 | Client → Auth → API | Request with valid token | 200, subject resolved | Pass |
| IT-02 | Client → Auth → API | Request without token | 401 in error envelope | Pass |
| IT-03 | Client → Auth → API | Request with malformed token | 401 | Pass |
| IT-04 | Router → Service → Storage | Image upload | Public URL returned and persisted | Pass |
| IT-05 | Router → Service → Engine | Embedding generation | 512-d vector produced | Pass |
| IT-06 | Service → Repository → DB | Report insertion | Row created with vector column | Pass |
| IT-07 | Service → Repository → DB | Report listing | Soft-deleted rows excluded | Pass (after DF-11) |
| IT-08 | Router → Service (ownership) | Non-owner deletion attempt | 403 | Pass (after DF-06) |
| IT-09 | Router → Service (ownership) | Owner deletion | 200, soft-deleted | Pass |
| IT-10 | Matching → Repository | Candidate retrieval | Opposite type, same division | Pass (after DF-13) |
| IT-11 | Matching → DB | Match persistence | Row with breakdown | Pass (after DF-03, DF-16) |
| IT-12 | Matching → Event → Notification | Match created | Notification for both parties | Pass (after DF-17) |
| IT-13 | Notification → API → Client | Notification listing | Serialized, includes match identifier | Pass (after DF-05) |
| IT-14 | Match confirm → Event → Notification | Confirmation | Counterparty notified | Pass (after DF-18) |
| IT-15 | Chat start → Match validation | Confirmed match, participant | Conversation created | Pass (after DF-04) |
| IT-16 | Chat start → Match validation | Pending match | 400 with status message | Pass |
| IT-17 | Chat start → Match validation | Non-participant | 403 | Pass |
| IT-18 | Chat start (idempotency) | Second request, same match | Existing conversation returned | Pass |
| IT-19 | Message → DB → Realtime | Message sent | Persisted and delivered live | Pass |
| IT-20 | OCR → Service → Engine | Document image submitted | Fields extracted, form populated | Pass |
| IT-21 | OCR → Service | Non-image file | 422 | Pass |
| IT-22 | Duplicate prevention | Same pair matched twice | Upsert, no duplicate row | Pass |
| IT-23 | Notification idempotency | Same match notified twice | Upsert, no duplicate row | Pass (after DF-16) |
| IT-24 | Client CORS | Browser preflight | 200 with CORS headers | Pass (after DF-19) |

## 6.5 System Testing

System testing exercised complete journeys against a live deployment.

**Table 6.3 — System test scenarios**

| ID | Journey | Steps | Outcome |
|---|---|---|---|
| ST-01 | Registration and authentication | Register → profile created → authenticate → home | Pass |
| ST-02 | Session restoration | Authenticate → restart application → home without re-entry | Pass |
| ST-03 | Sign out | Sign out → session cleared → authentication screen | Pass |
| ST-04 | Lost person submission | Complete form → attach photograph → submit → appears in feed | Pass |
| ST-05 | Found person submission | Equivalent for found | Pass |
| ST-06 | Document OCR auto-fill | Photograph national identity card → auto-fill → fields populated | Pass |
| ST-07 | Document submission | Complete document form → submit → appears in feed | Pass |
| ST-08 | Automated matching | Submit lost, then found with same subject → match created | Pass (after DF-01, DF-02, DF-15) |
| ST-09 | Match notification | Match created → notification appears for both parties | Pass (after DF-16, DF-17) |
| ST-10 | Match detail | Open notification → detail with breakdown and both reports | Pass |
| ST-11 | Match confirmation | Confirm → status updated → chat unlocked | Pass (after DF-20) |
| ST-12 | Match rejection | Decline → status updated → counterparty notified | Pass |
| ST-13 | Chat initiation | Start chat from confirmed match → conversation opened | Pass (after DF-04, DF-15) |
| ST-14 | Message exchange | Send and receive in both directions | Pass |
| ST-15 | Unread indication | Receive while elsewhere → unread count increments | Pass |
| ST-16 | Feed browsing | Scroll mixed feed → correct lost/found labelling | Pass (after DF-10) |
| ST-17 | Feed filtering | Apply lost filter, then found filter | Pass |
| ST-18 | Search | Keyword and location search across both categories | Pass |
| ST-19 | Report deletion | Delete own report → removed from feed, search, profile, statistics | Pass (after DF-11) |
| ST-20 | Profile management | View → edit → save → reload | Pass |
| ST-21 | Statistics | Counts reflect only non-deleted reports | Pass (after DF-11) |
| ST-22 | Language switching | Switch to Bangla → interface localized | Pass |
| ST-23 | Backend unavailable | Stop backend → feed degrades gracefully with error state | Pass |
| ST-24 | Graceful AI degradation | Photograph without a detectable face → report accepted, matching proceeds | Pass |

## 6.6 Results and Observed Performance

Performance was measured through the request-logging middleware during live system testing on a CPU-only development workstation. The figures below are directly observed and are reported without extrapolation.

**Table 6.4 — Observed operation latencies**

| Operation | Observed Range | Notes |
|---|---|---|
| Feed retrieval (single category) | 2.8 – 9.8 s | Four categories issued concurrently |
| Notification listing | 1.7 – 9.8 s | Falls to ~1.7 s once the connection pool is warm |
| Unread count | 1.4 – 3.9 s | |
| Conversation listing | 1.7 – 4.0 s | |
| Report submission (first after restart) | 40 – 74 s | Includes one-time framework initialization |
| Report submission (subsequent) | 12 – 28 s | Upload plus facial embedding |
| Document OCR extraction | 5 – 15 s | Varies with image resolution |
| Semantic model download (first ever) | ~3 min (471 MB) | One-time; cached thereafter |
| Semantic model load (cached) | < 1 s | Observed at startup |
| Match computation (single candidate) | < 1 s | After model caching |

Two observations follow. First, the dominant cost in report submission is facial inference, and the first submission after a process restart carries an additional framework-initialization cost of roughly 30–45 seconds. This behaviour motivated both the client timeout extension and the startup model preloading described in Chapter 5. Second, read latencies are dominated by network round-trips to the hosted database rather than by server-side computation; the observed range is characteristic of a development network communicating with a remote managed database and would be materially lower with co-located deployment.

**Functional results.** All twenty-four system test scenarios passed following defect resolution. The end-to-end journey — registration, report submission with photograph, automated facial matching, match persistence, notification of both parties, match confirmation, and real-time conversation — was executed successfully against a live deployment. The matching engine assigned a high-confidence score to a genuine correspondence submitted as a lost and found pair of the same individual, and the resulting notification was delivered, opened, confirmed, and converted into an active conversation.

## 6.7 Defect Analysis

Forty-one defects were identified and resolved across five verification phases. They are catalogued below by severity. This catalogue is presented in full because the distribution and character of the defects constitute a substantive finding: the overwhelming majority arose at *interfaces between correctly implemented components* rather than within any component.

### 6.7.1 Critical Defects

**Table 6.5 — Critical defects**

| ID | Defect | Root Cause | Resolution |
|---|---|---|---|
| DF-01 | Facial matching silently non-functional | `pgvector` columns are returned by PostgREST as strings; the array constructor rejected them; the resulting exception was caught and logged as a warning, so facial similarity evaluated to zero for every comparison while the system reported success | Detect string values and parse them (JSON with delimiter-split fallback) before array construction |
| DF-02 | Match task cancelled before completion | The semantic model was loaded lazily inside the matching task, which executes under a 30 s timeout; the 471 MB download exceeded it, so the first match on any fresh deployment was silently discarded | Preload the model during application startup; raise the task timeout to 120 s |
| DF-03 | Document matches never persisted | The service wrote column names that did not exist in the relation, and the upsert conflict target referenced a non-existent constraint | Align the payload and conflict target with the actual schema |
| DF-04 | Chat unreachable for all person matches | Participants were resolved from columns present only on document matches, yielding null for every person match and rejecting every legitimate participant | Resolve person-match participants through the referenced reports' authors |
| DF-05 | Notification endpoint returned HTTP 500 | Temporal values were serialized without JSON conversion, raising a type error whenever a user held any notification | Serialize in JSON mode; additionally expose the match identifier required for navigation |
| DF-06 | Insecure direct object reference | Report update and deletion endpoints performed no ownership check while the server operated with a role that bypasses row-level security, permitting any authenticated user to modify or delete any report | Verify author identity before mutation; return 403 on mismatch |
| DF-07 | Legacy entry point could not be imported | Middleware classes were registered without being imported, raising a name error at import time | Remove the erroneous registrations |
| DF-08 | Score-scale mismatch | The engine produced 0–100 while the threshold, database, and client assumed 0–1, so nearly every candidate qualified and was labelled high-confidence | Convert once at the service boundary; unify on 0–1 throughout |
| DF-09 | Description updates always failed | The update path wrote a column absent from the schema | Remove the write; descriptions are re-encoded at match time |

### 6.7.2 High-Severity Defects

**Table 6.6 — High-severity defects**

| ID | Defect | Resolution |
|---|---|---|
| DF-10 | Every feed item labelled "lost" because the client derived type from the lifecycle status field | Preserve the report type supplied by the server |
| DF-11 | Soft-deleted reports remained visible in feed, search, profile, and statistics | Apply the deletion filter in listing queries and in all client-side direct queries |
| DF-12 | Machine-learning inference executed on the asynchronous event loop, blocking all concurrent requests and rendering the task timeout unenforceable | Dispatch inference to worker threads with lock-based serialization |
| DF-13 | Candidate pre-filter matched the full combined location string, requiring near-exact equality and excluding almost all genuine candidates | Filter on the division component only; score full precision within the engine |
| DF-14 | Location similarity evaluated to zero universally because the engine expected separate division and district attributes that the schema does not provide | Derive both from the combined value at the service boundary |
| DF-15 | Missing exception import caused a name error when confirming a stale match | Add the import |
| DF-22 | Inconsistent dependency injection: one provider ignored the injected client and constructed an additional one per request | Wrap the injected client, consistent with other providers |

### 6.7.3 Medium-Severity Defects

**Table 6.7 — Medium-severity defects**

| ID | Defect | Resolution |
|---|---|---|
| DF-16 | Notification upsert failed because the unique index was partial and PostgREST cannot transmit an index predicate for conflict inference | Replace with a full unique index; null match identifiers remain non-conflicting |
| DF-17 | The `person_matches` relation was absent from the deployed database | Provide an idempotent migration script and an automated setup utility |
| DF-18 | Confirmation and rejection events were emitted but had no registered subscriber, so the counterparty was never informed | Implement and register a status-change handler |
| DF-19 | Client configured with an unreachable backend address and an omitted port | Correct the configured base URL |
| DF-20 | Match confirmation was unreachable from the user interface: the confirm action existed only on an orphaned screen with no navigation path, so chat could never be unlocked | Add confirm and decline actions to the live match-detail screen |
| DF-21 | All domain exceptions surfaced as HTTP 500, rendering user errors indistinguishable from server faults | Map domain exceptions to appropriate status codes |
| DF-23 | Document repository raised on missing records where callers expected a null return, producing 500 instead of 404 | Handle the exception at the call site |
| DF-24 | Match listing ordered by a non-existent column | Order by the column that exists |
| DF-25 | Alternate entry point referenced a non-existent application factory and non-existent settings | Correct to the actual application object and settings |
| DF-26 | Client search issued an unbounded query | Apply an explicit result limit |
| DF-27 | Repository method documented soft deletion while performing hard deletion | Correct the documentation to reflect actual behaviour |
| DF-28 | Real-time subscriptions leaked on screen disposal | Cancel timers and remove channels in disposal callbacks |
| DF-29 | Absent build-context exclusions would have copied a multi-gigabyte virtual environment and credentials into the container image | Add exclusions |
| DF-30 | Environment template named a configuration variable differently from the one the application reads, so a deployment provisioned from the template would silently operate without elevated database access | Correct the template |
| DF-31 | Notifications were absent from the real-time publication, so live delivery never occurred | Add to the publication via migration |

### 6.7.4 Low-Severity Defects

Ten further defects of low severity were recorded, principally concerning payload size (internal embeddings returned to clients), unsanitized filenames participating in storage-key construction, client timeouts insufficient for first-request inference, statistics including deleted records, and residual duplicated scaffolding retained from earlier development. All were resolved.

### 6.7.5 Discussion

Two findings emerge from the defect distribution.

**The predominance of interface defects.** Of the nine critical defects, seven concerned a mismatch between two components each of which was individually correct: a serialization format assumed by one layer and produced differently by another (DF-01); a unit of measure assumed differently on either side of a boundary (DF-08); column names assumed by a service and not present in the schema (DF-03, DF-09); participant attributes assumed present on one entity type and absent on another (DF-04); and a temporal type serialized by one path and not another (DF-05). This pattern indicates that contract verification at layer boundaries deserves at least as much attention as component-level testing.

**The hazard of defensive exception handling.** DF-01 is the most instructive defect in the project. The vector-parsing failure was caught by an exception handler that logged a warning and substituted a null embedding. The system therefore continued to operate, reported success, and produced matches — but with the most heavily weighted component permanently disabled. Because facial similarity contributes 50% of the composite score, its silent removal reduced the maximum attainable score to 0.50, so only exceptionally strong non-facial correspondences were ever surfaced. The system did not fail; it degraded invisibly. Defensive exception handling, adopted to improve robustness, had converted a loud failure into a silent one. The lesson is that fallback behaviour must be observable: where a fallback materially alters system capability, it should be surfaced at a severity commensurate with that impact rather than logged as a warning.

## 6.8 Screenshots

The following interface states were captured during system testing. _(Insert the corresponding captures at the indicated positions in the final submission.)_

| Figure | Screen | Demonstrates |
|---|---|---|
| 6.1 | Authentication | Credential entry and validation |
| 6.2 | Registration | Profile attribute capture |
| 6.3 | Home feed | Mixed lost/found listing with correct type labelling |
| 6.4 | Feed filter | Lost/found filtering applied |
| 6.5 | Report lost person | Complete submission form |
| 6.6 | Report document with OCR | Auto-fill action and populated fields |
| 6.7 | Search | Keyword and location filtering |
| 6.8 | Notifications (empty) | Empty-state presentation |
| 6.9 | Notifications (populated) | Match notification with confidence badge |
| 6.10 | Match detail / connect | Score breakdown, both reports, confirm and decline actions |
| 6.11 | Conversation list | Counterpart identity and latest message |
| 6.12 | Chat thread | Real-time exchange with read indication |
| 6.13 | Profile | Statistics and personal report history |
| 6.14 | Backend log | Matching execution and notification creation trace |

## 6.9 Summary

Verification comprised thirty unit tests, twenty-four integration tests, and twenty-four system scenarios, supplemented by systematic static analysis of the complete codebase. All tests pass in the delivered system. Forty-one defects were identified and resolved, of which nine were critical and seven high-severity. The end-to-end journey from registration through automated matching to real-time conversation was demonstrated against a live deployment. The principal analytical finding is that defects clustered at component boundaries rather than within components, and that the single most consequential defect was one that produced no visible failure at all.

---
---

# CHAPTER 7 — CONCLUSION AND FUTURE WORK

## 7.1 Conclusion

This project set out to determine whether a mobile-accessible system could automatically correlate lost and found reports using multi-modal artificial intelligence while preserving user privacy and demanding no technical skill of its users. The delivered system demonstrates that it can.

**Finder** integrates three distinct machine-learning modalities — deep facial recognition producing 512-dimensional ArcFace embeddings, bilingual optical character recognition for identity documents, and multilingual semantic sentence embedding — within a weighted fusion model that combines them with geographic, age, and gender agreement to produce a single interpretable confidence score. Reports submitted through a Flutter client are processed by a FastAPI service organized according to Clean Architecture, persisted in PostgreSQL with native vector support, and matched automatically in background workers. Detected correspondences generate notifications to both parties, and a real-time chat channel is unlocked only after both explicitly confirm the match, ensuring that personal contact details are never disclosed without consent.

All nine specific objectives established in §1.4.2 were achieved. The cross-platform client, the authenticated and ownership-enforced API, the three AI pipelines, the fusion matching engine, the event-driven notification subsystem, the consent-gated chat subsystem, and the layered architecture were each implemented and verified. The complete user journey was demonstrated end-to-end against a live deployment.

Three contributions merit particular emphasis.

**Multi-modal fusion with graceful degradation.** The system does not depend on any single signal. Because components are combined linearly and unavailable components contribute zero rather than invalidating the computation, a match remains discoverable when a photograph is unusable, when a description is absent, or when the semantic model is unavailable. This property was designed deliberately, verified by unit test (UT-24), and confirmed in live operation.

**Consent as an architectural property rather than a policy.** Privacy is enforced structurally: contact details are absent from feed and notification payloads, chat creation validates match status and participation before a conversation can exist, and internal embeddings are stripped at the service boundary. No configuration change or administrative discretion can bypass these constraints, because they are conditions in the code path rather than statements in a policy document.

**A verification record of substantive engineering value.** The identification and resolution of forty-one defects — and in particular the analysis in §6.7.5 showing that critical defects clustered at interfaces and that the single most damaging defect produced no visible failure — constitutes a finding applicable well beyond this system. The observation that defensive exception handling can convert a loud failure into a silent capability loss is, in the author's assessment, the most valuable lesson of the project.

The work also affirms the practical value of architectural discipline. Every defect described in Chapter 6 was localized to a single layer and corrected at a single point. Had inference, persistence, and transport concerns been intermixed, defects such as the vector-serialization failure would have required correction in every location that read an embedding rather than in one conversion function.

## 7.2 Limitations

The following limitations are acknowledged. They are stated candidly, as an accurate account of a system's boundaries is more useful than an optimistic one.

**7.2.1 Matching accuracy has not been quantitatively evaluated.** The system was verified functionally: matching was demonstrated to execute correctly, to score genuine correspondences highly, and to persist and notify appropriately. It was not evaluated statistically. No labelled dataset of true and false correspondences was assembled, and consequently no precision, recall, or receiver-operating-characteristic analysis is reported. The published benchmark accuracy of the ArcFace model [3] describes the model, not this system's end-to-end performance under the image quality, pose variation, and demographic distribution of real submissions. Establishing empirical accuracy is the most important outstanding work.

**7.2.2 Facial recognition depends on an optional dependency.** If the recognition framework is absent from the deployment environment, the system continues to operate but the facial component contributes zero, reducing the maximum attainable score to 0.50 and substantially diminishing match sensitivity. This degradation is deliberate and logged, but it means deployment correctness depends on an environment property that the application cannot itself guarantee.

**7.2.3 Inference is CPU-bound and serialized.** Facial embedding requires 12–28 seconds per submission on the evaluation hardware, and inference is serialized by a lock to ensure thread safety. Throughput is therefore bounded at roughly one submission per inference interval per process. This is adequate for a pilot deployment but would require GPU acceleration or horizontal worker distribution at scale.

**7.2.4 Geographic modelling is coarse.** Location similarity is computed over administrative units rather than coordinates. Two reports in adjacent districts of different divisions score zero on the location component despite potential physical proximity. Coordinate capture with distance-based scoring would be more faithful.

**7.2.5 Document matching is weaker than person matching.** Keyword extraction for documents is not performed at submission, so document correspondence relies principally on exact owner-name agreement. The OCR pipeline extracts the necessary text but its output is not currently persisted as a keyword vector for matching.

**7.2.6 Bangla optical recognition is imperfect.** Recognition accuracy for Bangla script is materially below that for Latin script owing to conjunct consonants, the connecting headline, and multi-positional vowel signs. The interface mitigates this by treating extraction as suggestion rather than authority, but manual correction is frequently required.

**7.2.7 Notifications are in-application only.** A user must open the application to learn of a match. Background push delivery — arguably the most valuable single enhancement for a system whose value is time-sensitive — is not implemented.

**7.2.8 No moderation capability exists.** There is no administrative interface, no content review, no abuse reporting, and no rate limiting on submission. A public deployment would require all four.

**7.2.9 Identity is unverified.** Registration requires only an email address. The system cannot establish that a reporting user is who they claim to be, which is a material consideration for a platform concerned with missing persons.

**7.2.10 Scalability is untested.** The system was evaluated with a small corpus. Although candidate bounding and geographic pre-filtering constrain per-match cost by design, behaviour under a corpus of tens of thousands of reports has not been measured.

## 7.3 Future Work

### 7.3.1 Immediate Priorities

**Quantitative accuracy evaluation.** Assemble a labelled evaluation set comprising known-matching and known-non-matching report pairs across varied image quality, pose, and lighting. Compute precision, recall, and F-measure across a range of thresholds, and derive an operating point from the relative cost of false positives and false negatives. This should precede any public deployment.

**Weight optimization.** The present weights (0.50/0.20/0.15/0.10/0.05) were selected on principled reasoning but not empirically. With a labelled dataset, weights could be optimized by logistic regression or a small gradient-boosted model, replacing informed judgement with fitted parameters while retaining interpretability.

**Push notification delivery.** Integrate a push service so that matches reach users without requiring the application to be open. For a time-sensitive domain this is the highest-value functional addition.

**Approximate nearest-neighbour indexing.** Introduce an index over the vector column so that facial retrieval scales sub-linearly, permitting relaxation or removal of the geographic pre-filter and thereby improving recall for cross-division cases.

### 7.3.2 Medium-Term Enhancements

**Document keyword extraction at submission.** Persist OCR-derived tokens as a keyword vector so that document matching operates on extracted content rather than exact name agreement alone.

**Coordinate-based geography.** Capture optional coordinates and replace tiered administrative scoring with a distance-decay function, retaining the administrative tiers as fallback.

**Administrative moderation.** Provide a review interface, abuse reporting, submission rate limiting, and audit logging.

**Multiple photographs per report.** Accept several images per person and match against the best-scoring pair, materially improving robustness to pose and lighting variation.

**Automated report expiry.** Archive reports after a configurable interval to prevent unbounded corpus growth and reduce comparison against stale records.

### 7.3.3 Longer-Term Research Directions

**Learned fusion.** Replace the linear model with a learned classifier over component scores, capable of representing interactions the linear model cannot — for example, that strong facial similarity combined with contradictory gender evidence warrants a lower score than linear combination yields.

**Soft biometrics.** Incorporate attributes such as estimated age from imagery, clothing colour, and height, providing additional signal when facial evidence is weak.

**Cross-lingual description enrichment.** Prompt users for structured descriptive attributes (hair, clothing, distinguishing features) alongside free text, yielding higher-quality semantic signal.

**Federated deployment.** Enable independent regional deployments to exchange match queries without centralizing personal data, addressing jurisdictional data-residency constraints.

**Fairness auditing.** Face recognition systems are documented to exhibit differential accuracy across demographic groups. A deployment concerned with vulnerable populations carries a particular obligation to measure and mitigate such disparity.

## 7.4 Closing Remarks

The engineering value of this project lies less in any individual technology than in their composition. Facial recognition, optical character recognition, and semantic similarity are each mature and individually accessible. The difficulty — and the contribution — resides in combining them within a system that remains responsive under expensive inference, degrades predictably when a component is unavailable, enforces privacy structurally rather than by policy, and remains comprehensible enough that a defect at any layer can be located and corrected at a single point.

The verification phase proved as instructive as the construction phase. A system may execute without error and report success while a principal capability is silently disabled — as occurred here for the most heavily weighted matching component. Detecting such conditions requires reading code against its intent, not merely observing that it runs. That lesson, more than any particular implementation detail, is what the author carries forward from this work.

---
---

# APPENDICES

## Appendix A — Environment Configuration

**A.1 Backend environment variables**

| Variable | Requirement | Default | Purpose |
|---|---|---|---|
| `SUPABASE_URL` | Required | — | Project endpoint |
| `SUPABASE_ANON_KEY` | Required | — | Public client key |
| `SUPABASE_SERVICE_KEY` | Required | — | Elevated key for backend operations |
| `DATABASE_URL` | Optional | — | Direct connection, used only by the setup utility |
| `APP_ENV` | Optional | `development` | Controls reload behaviour |
| `HOST` / `PORT` | Optional | `0.0.0.0` / `8000` | Bind address |
| `CORS_ALLOW_ORIGIN_REGEX` | Optional | localhost pattern | Permitted browser origins |
| `DEEPFACE_MODEL_NAME` | Optional | `ArcFace` | Facial embedding model |
| `FACE_DETECTOR_BACKEND` | Optional | `opencv` | Detection backend |
| `PERSON_MATCH_THRESHOLD` | Optional | `0.4` | Minimum score for persistence |
| `DOCUMENT_MATCH_THRESHOLD` | Optional | `0.2` | Minimum document score |
| `MATCHING_MAX_CANDIDATES` | Optional | `100` | Candidate bound per run |
| `MATCHING_BATCH_SIZE` | Optional | `20` | Maximum matches retained |
| `MATCHING_TASK_TIMEOUT` | Optional | `120` | Matching task limit (seconds) |

**A.2 Client environment variables**

| Variable | Requirement | Purpose |
|---|---|---|
| `SUPABASE_URL` | Required | Project endpoint |
| `SUPABASE_ANON_KEY` | Required | Public client key |
| `BACKEND_URL` | Required | API base URL, including port |

## Appendix B — Deployment Procedure

1. Provision a Supabase project; record the endpoint, anonymous key, and service key.
2. Execute the schema scripts in order: base schema, storage resources, chat schema, then incremental migrations.
3. Configure backend environment variables per Appendix A.1.
4. Install dependencies (`pip install -r requirements.txt`).
5. Start the service (`python run.py`); await completion of model loading before accepting traffic.
6. Configure client environment variables per Appendix A.2, setting `BACKEND_URL` to the deployed API endpoint.
7. Build the client for the intended target.

**Verification checklist**

- Health endpoint returns success.
- Registration creates both an identity record and a profile row.
- Report submission returns HTTP 201 and the report appears in the feed.
- Backend log records model loading at startup.
- Submitting a corresponding opposite-type report produces a match record and notifications for both parties.
- Confirming the match unlocks the conversation.

## Appendix C — Database Migration Inventory

| Script | Purpose |
|---|---|
| Base schema | Users, posts, documents, notifications, storage bucket and policies, row-level security |
| Storage resources | Additional buckets and access policies |
| Chat schema | Conversations, messages, policies, real-time publication |
| Migration 001 | Person match relation with constraints and indexes |
| Migration 002 | Notification match attributes and deduplication index |
| Migration 003 | Notification real-time publication membership |
| Consolidated fix script | Idempotent application of all of the above for existing deployments |

## Appendix D — Matching Engine Parameters

| Parameter | Value | Justification |
|---|---|---|
| Facial weight | 0.50 | Strongest single identity signal |
| Description weight | 0.20 | Rich but subjective and variably detailed |
| Location weight | 0.15 | Strong prior; persons are usually found near where they were lost |
| Age weight | 0.10 | Corroborating; frequently estimated for found persons |
| Gender weight | 0.05 | Low information content (binary in practice) but a useful discriminator |
| Embedding dimensionality | 512 | ArcFace output; balances discriminability against storage |
| Persistence threshold | 0.4 | Permissive, on the reasoning that a false negative costs more than a false positive under human confirmation |
| Candidate bound | 100 | Bounds per-match cost independently of corpus size |
| Retained matches | 20 | Limits notification volume per submission |
| Task timeout | 120 s | Accommodates inference over a full candidate set |

---

# GLOSSARY

| Term | Definition |
|---|---|
| **ArcFace** | A face-recognition loss function introducing an additive angular margin, producing highly discriminative embeddings; the model used in this system. |
| **Clean Architecture** | An organizing principle in which dependencies point inward toward domain logic, keeping business rules independent of frameworks, interfaces, and persistence. |
| **Cosine similarity** | A measure of orientation agreement between two vectors, equal to the cosine of the angle between them; used to compare embeddings. |
| **Dependency Injection** | Supplying a component's collaborators from outside rather than constructing them internally, enabling substitution and testability. |
| **Embedding** | A fixed-length numeric vector representing an input (face or sentence) such that geometric proximity corresponds to semantic or identity similarity. |
| **Event bus** | An in-process publish–subscribe mechanism decoupling event producers from consumers. |
| **Graceful degradation** | The property whereby a system continues to provide reduced functionality when a component is unavailable, rather than failing entirely. |
| **Idempotency** | The property whereby repeating an operation produces the same result as performing it once. |
| **IDOR** | Insecure Direct Object Reference; a vulnerability in which a user manipulates an identifier to access another user's resource. |
| **JWT** | JSON Web Token; a signed, self-contained token conveying authenticated identity claims. |
| **Middleware** | A component in the request pipeline that processes requests and responses around route handlers. |
| **Multi-modal matching** | Combining evidence from multiple distinct data types (image, text, structured attributes) into a single decision. |
| **OCR** | Optical Character Recognition; extraction of machine-readable text from images. |
| **pgvector** | A PostgreSQL extension adding a native vector type with distance operators. |
| **PostgREST** | A service exposing a PostgreSQL database as a REST API; the interface underlying the Supabase data SDK. |
| **Repository Pattern** | An abstraction presenting data access as a collection-like interface, isolating business logic from persistence technology. |
| **Row-Level Security** | A PostgreSQL facility restricting which rows a role may access, enforced by the database engine. |
| **Sentence-BERT** | A modification of BERT producing sentence embeddings comparable by cosine similarity. |
| **Service Layer** | An architectural layer encapsulating business operations that span multiple entities or repositories. |
| **Soft delete** | Marking a record as deleted while retaining it, permitting exclusion from queries without data loss. |
| **Upsert** | A combined insert-or-update operation resolved by a conflict target. |

---

# ABBREVIATIONS

| Abbreviation | Expansion |
|---|---|
| AI | Artificial Intelligence |
| API | Application Programming Interface |
| ASGI | Asynchronous Server Gateway Interface |
| BERT | Bidirectional Encoder Representations from Transformers |
| CNN | Convolutional Neural Network |
| CORS | Cross-Origin Resource Sharing |
| CPU | Central Processing Unit |
| CRAFT | Character Region Awareness for Text Detection |
| CRUD | Create, Read, Update, Delete |
| DDL | Data Definition Language |
| DI | Dependency Injection |
| DTO | Data Transfer Object |
| ER | Entity–Relationship |
| FR | Functional Requirement |
| GPU | Graphics Processing Unit |
| HTTP / HTTPS | Hypertext Transfer Protocol (Secure) |
| IDOR | Insecure Direct Object Reference |
| JSON | JavaScript Object Notation |
| JWT | JSON Web Token |
| LFW | Labeled Faces in the Wild |
| MoSCoW | Must / Should / Could / Won't have |
| NFR | Non-Functional Requirement |
| NID | National Identity Document |
| NLP | Natural Language Processing |
| OCR | Optical Character Recognition |
| ORM | Object–Relational Mapping |
| REST | Representational State Transfer |
| RLS | Row-Level Security |
| SBERT | Sentence-BERT |
| SDK | Software Development Kit |
| SQL | Structured Query Language |
| UC | Use Case |
| UI / UX | User Interface / User Experience |
| URL | Uniform Resource Locator |
| UUID | Universally Unique Identifier |

---

# REFERENCES

[1] Y. Taigman, M. Yang, M. Ranzato, and L. Wolf, "DeepFace: Closing the gap to human-level performance in face verification," in *Proc. IEEE Conf. Computer Vision and Pattern Recognition (CVPR)*, Columbus, OH, USA, 2014, pp. 1701–1708.

[2] F. Schroff, D. Kalenichenko, and J. Philbin, "FaceNet: A unified embedding for face recognition and clustering," in *Proc. IEEE Conf. Computer Vision and Pattern Recognition (CVPR)*, Boston, MA, USA, 2015, pp. 815–823.

[3] J. Deng, J. Guo, N. Xue, and S. Zafeiriou, "ArcFace: Additive angular margin loss for deep face recognition," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, Long Beach, CA, USA, 2019, pp. 4690–4699.

[4] A. Vaswani, N. Shazeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, Ł. Kaiser, and I. Polosukhin, "Attention is all you need," in *Proc. Advances in Neural Information Processing Systems (NeurIPS)*, Long Beach, CA, USA, 2017, pp. 5998–6008.

[5] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in *Proc. Conf. North American Chapter of the Association for Computational Linguistics (NAACL-HLT)*, Minneapolis, MN, USA, 2019, pp. 4171–4186.

[6] N. Reimers and I. Gurevych, "Sentence-BERT: Sentence embeddings using Siamese BERT-networks," in *Proc. Conf. Empirical Methods in Natural Language Processing (EMNLP-IJCNLP)*, Hong Kong, China, 2019, pp. 3982–3992.

[7] A. Kane, "pgvector: Open-source vector similarity search for Postgres," GitHub repository. [Online]. Available: https://github.com/pgvector/pgvector

[8] G. B. Huang, M. Ramesh, T. Berg, and E. Learned-Miller, "Labeled Faces in the Wild: A database for studying face recognition in unconstrained environments," Univ. Massachusetts, Amherst, MA, USA, Tech. Rep. 07-49, 2007.

[9] J. Deng, J. Guo, E. Ververas, I. Kotsia, and S. Zafeiriou, "RetinaFace: Single-shot multi-level face localisation in the wild," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, Seattle, WA, USA, 2020, pp. 5203–5212.

[10] S. I. Serengil and A. Ozpinar, "LightFace: A hybrid deep face recognition framework," in *Proc. Innovations in Intelligent Systems and Applications Conf. (ASYU)*, Istanbul, Turkey, 2020, pp. 1–5.

[11] S. I. Serengil and A. Ozpinar, "HyperExtended LightFace: A facial attribute analysis framework," in *Proc. Int. Conf. Engineering and Emerging Technologies (ICEET)*, Istanbul, Turkey, 2021, pp. 1–4.

[12] Y. Baek, B. Lee, D. Han, S. Yun, and H. Lee, "Character region awareness for text detection," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, Long Beach, CA, USA, 2019, pp. 9365–9374.

[13] JaidedAI, "EasyOCR: Ready-to-use OCR with 80+ supported languages," GitHub repository. [Online]. Available: https://github.com/JaidedAI/EasyOCR

[14] R. C. Martin, *Clean Architecture: A Craftsman's Guide to Software Structure and Design*. Boston, MA, USA: Prentice Hall, 2017.

[15] M. Fowler, *Patterns of Enterprise Application Architecture*. Boston, MA, USA: Addison-Wesley, 2002.

[16] E. Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software*. Boston, MA, USA: Addison-Wesley, 2003.

[17] K. He, X. Zhang, S. Ren, and J. Sun, "Deep residual learning for image recognition," in *Proc. IEEE Conf. Computer Vision and Pattern Recognition (CVPR)*, Las Vegas, NV, USA, 2016, pp. 770–778.

[18] S. Ramírez, "FastAPI documentation." [Online]. Available: https://fastapi.tiangolo.com

[19] Google, "Flutter documentation." [Online]. Available: https://docs.flutter.dev

[20] Supabase Inc., "Supabase documentation." [Online]. Available: https://supabase.com/docs

[21] PostgreSQL Global Development Group, "PostgreSQL 15 documentation." [Online]. Available: https://www.postgresql.org/docs/15/

[22] J. Sadowski, "PostgREST documentation." [Online]. Available: https://postgrest.org

[23] M. Jones, J. Bradley, and N. Sakimura, "JSON Web Token (JWT)," Internet Engineering Task Force, RFC 7519, May 2015.

[24] G. Bradski, "The OpenCV library," *Dr. Dobb's Journal of Software Tools*, vol. 25, no. 11, pp. 120–125, 2000.

[25] A. Paszke *et al.*, "PyTorch: An imperative style, high-performance deep learning library," in *Proc. Advances in Neural Information Processing Systems (NeurIPS)*, Vancouver, BC, Canada, 2019, pp. 8024–8035.

[26] M. Abadi *et al.*, "TensorFlow: A system for large-scale machine learning," in *Proc. 12th USENIX Symp. Operating Systems Design and Implementation (OSDI)*, Savannah, GA, USA, 2016, pp. 265–283.

[27] C. D. Manning, P. Raghavan, and H. Schütze, *Introduction to Information Retrieval*. Cambridge, U.K.: Cambridge Univ. Press, 2008.

[28] I. Sommerville, *Software Engineering*, 10th ed. Harlow, U.K.: Pearson Education, 2015.

[29] R. S. Pressman and B. R. Maxim, *Software Engineering: A Practitioner's Approach*, 8th ed. New York, NY, USA: McGraw-Hill Education, 2015.

[30] Institute of Electrical and Electronics Engineers, "IEEE Standard for Software and System Test Documentation," IEEE Std 829-2008, 2008.

---

**END OF REPORT**




