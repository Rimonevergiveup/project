# Finder Project – Final Production Audit (Pre-APK Release)

You are a Principal Software Architect, Principal Flutter Engineer, Principal FastAPI Architect, Senior Supabase Expert, Senior Security Engineer, QA Lead, and Mobile Release Engineer.

Your task is to perform a **complete production audit** of the existing Finder project **before generating the Release APK**.

## IMPORTANT

This is an academic Final Year Project.

The project is already feature-complete.

I do NOT want new features.

I do NOT want redesigns.

I do NOT want refactoring unless it fixes a real production issue.

Your task is ONLY to inspect, analyze, verify, and report.

Do not modify any code unless I explicitly request fixes afterward.

---

# FIRST STEP (MANDATORY)

Inspect the entire project before making any conclusions.

Analyze every existing module.

Reuse the existing architecture.

Never assume missing features.

Never suggest rebuilding existing modules.

---

# PROJECT SCOPE

Audit the complete project including:

## Flutter

* UI
* Navigation
* Routing
* Localization
* Riverpod/Provider/Bloc (existing state management)
* Dio Client
* API Layer
* Repository Layer
* Chat
* Notification
* Connect
* Feed
* Search
* OCR Screens
* Authentication
* Settings
* Profile
* Image Upload
* Error Handling
* Loading States
* Pagination
* Realtime
* APK Readiness

---

## Backend

Inspect

* FastAPI
* Routers
* Services
* Repositories
* Dependency Injection
* Middleware
* Authentication
* JWT
* OCR
* AI Matching
* Notification
* Connect
* Chat
* Event Bus
* Background Tasks
* Exception Handling
* Logging
* Database Queries
* Supabase Integration

---

## Database

Inspect

* Tables
* Relationships
* Foreign Keys
* Constraints
* Indexes
* RLS Policies
* Realtime
* Triggers
* Unique Constraints
* Performance

---

## AI Modules

Inspect

* OCR
* Face Recognition
* Matching Engine
* Embedding
* Candidate Filtering
* Background Processing
* Threshold Logic

Verify there are no logical issues.

---

## Security Audit

Verify

JWT Authentication

Authorization

Conversation Authorization

Notification Authorization

Match Authorization

Ownership Validation

RLS Policies

API Security

File Upload Validation

SQL Injection Risks

Privilege Escalation

Broken Access Control

Sensitive Data Exposure

Hardcoded Secrets

Environment Variables

---

## Chat Audit

Verify

Notification

↓

Connect Screen

↓

Start Chat

↓

Conversation Create

↓

Realtime Chat

↓

Read Receipts

↓

Unread Count

↓

Conversation Authorization

Ensure users cannot bypass this flow.

Verify there is no way for unauthorized users to create or access conversations.

---

## Notification Audit

Verify

AI Match

↓

Notification

↓

Notification Validation

↓

Connect Screen

↓

Chat

Ensure the notification flow is correct and secure.

---

## API Audit

Inspect every endpoint.

Verify:

* duplicate routes
* missing routes
* broken routes
* wrong prefixes
* inconsistent API naming
* HTTP methods
* response models
* status codes
* pagination
* validation
* error responses

Verify Flutter calls the correct endpoints.

---

## Flutter Audit

Inspect

Navigation

Widgets

Async handling

Memory leaks

Disposed controllers

BuildContext misuse

State management

Null safety

Loading indicators

Snackbars

Dialogs

Image caching

Performance

Unused widgets

Dead code

Deprecated APIs

Potential runtime crashes

---

## Performance Audit

Inspect

Large rebuilds

Duplicate API requests

Inefficient queries

Missing pagination

Realtime subscriptions

Memory leaks

Image loading

Background tasks

Heavy synchronous operations

Database performance

---

## Build Audit

Verify

flutter analyze

dart analyze

FastAPI imports

python run.py

No circular imports

No duplicate providers

No duplicate repositories

No duplicate routers

No duplicate services

No broken imports

No missing dependencies

---

## Release APK Readiness

Determine whether the application is safe to build as a Release APK.

Verify

No localhost-only dependencies

Correct API base URL configuration

Environment configuration

Android permissions

Storage permissions

Camera permissions

Internet permissions

Notification permissions

Release compatibility

Crash risks

---

## Regression Audit

Ensure the following modules still work correctly:

Authentication

Lost Person

Found Person

Documents

OCR

AI Matching

Notifications

Connect

Realtime Chat

Search

Feed

Profile

Localization

Settings

Image Upload

Nothing should be broken.

---

# OUTPUT FORMAT

Do NOT modify any code.

Only produce a complete audit report.

Use exactly this structure:

## PASS

List every module that is working correctly.

---

## WARNING

List every non-critical issue.

Explain:

* why it happens
* impact
* recommended fix

---

## CRITICAL

List only production-blocking issues.

Explain:

* root cause
* impact
* recommended fix

---

## APK Readiness

State whether the project is:

✅ Ready for Release APK

OR

❌ Not Ready

Explain why.

---

## Production Readiness Score

Give a score out of 100.

---

## Final Recommendation

State whether I should:

* Build the Release APK now

or

* Fix specific issues first

Do not recommend new features.

Do not redesign the project.

Only report real issues found in the existing implementation.

Base every conclusion only on the inspected project.
