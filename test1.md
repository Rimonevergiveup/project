# Connect System Implementation (Production-Ready)

Implement the **Connect System** for the Finder application.

The AI Matching Engine and Notification System are already completed and working correctly.

Your task is to build the Connect System without breaking any existing functionality.

---

# Primary Goal

When two reports are successfully matched:

Lost Post → Found Post → AI Match → Notification → Connect Screen → Chat

The Connect Screen becomes the bridge between Notification and Chat.

---

# Mandatory Constraints

## Existing Features MUST NOT Break

Do NOT modify or break:

* Authentication
* OCR
* Home Feed
* Search
* Post Creation
* AI Matching Engine
* Notification System
* Existing API routes
* Existing Database Schema
* Existing Flutter Navigation
* Existing Riverpod Providers
* Existing Repositories

Only extend the project.

Never redesign existing architecture.

---

# Backend

## 1. Match Details API

If it does not already exist, create:

GET /api/v1/matches/{match_id}

Return

```json
{
  "success": true,
  "data": {
    "match_id": "...",
    "match_type": "person",
    "status": "matched",
    "confidence_level": "High",
    "similarity_score": 0.91,
    "matched_fields": {...},

    "lost_post": {...},
    "found_post": {...},

    "lost_user": {...},
    "found_user": {...}
  }
}
```

The response should include:

* Match information
* Lost report
* Found report
* Lost user profile
* Found user profile

---

## 2. Match Validation

Before returning the response:

Verify

* Match exists
* Status is NOT rejected
* Status is NOT expired

If invalid

Return

404

or

```json
{
"success":false,
"message":"This match is no longer available."
}
```

using the existing API response format.

---

## 3. User Information

Return only safe profile information.

Include

* id
* full_name
* profile_image
* email (only if already public)
* phone (only if your project already exposes it)

Never expose private information.

---

# Flutter

## Connect Screen

Create or update

connect_screen.dart

The screen opens from Notification.

Load match information using

GET /api/v1/matches/{match_id}

---

## UI Layout

Display

### Match Summary

* Match Confidence
* Similarity Score
* Match Status

---

### Lost Report

Show

* Image
* Name
* Location
* Date
* Description

---

### Found Report

Show

* Image
* Name
* Location
* Date
* Description

---

### Matched Fields

Display all matched fields returned from backend.

Example

* Face Similarity
* Name Similarity
* OCR Similarity
* Description Similarity
* Location Similarity

---

### User Information

Display

Lost User

* Avatar
* Name

Found User

* Avatar
* Name

---

### Status Badge

Show

Pending

Matched

Confirmed

Rejected

Expired

using different colors.

---

### Chat Button

Display

Start Chat

ONLY IF

status == matched

OR

status == confirmed

Disable button when

Rejected

Expired

Pending

---

# Navigation

Notification

↓

Connect Screen

↓

Chat Screen

When notification is tapped

1.

Mark notification as read

2.

Validate match

3.

Open Connect Screen

Never navigate directly to Chat.

---

# Error Handling

If

match deleted

show

"This match is no longer available."

If

network error

show retry button.

Never crash.

---

# Loading State

While loading

Display skeleton placeholders.

Do not show blank screen.

---

# Repository

Reuse existing repositories.

If needed

extend

MatchRepository

ConnectRepository

Do NOT create duplicate repositories.

---

# Riverpod

Reuse existing providers.

Only add new providers if absolutely necessary.

Dispose providers correctly.

Avoid duplicate API calls.

---

# Performance

Cache loaded match details.

Avoid requesting the same match repeatedly.

---

# Security

Never allow a user to access another user's private match.

Always verify authorization.

---

# Final Validation

Before completing implementation verify:

* python run.py starts successfully
* flutter analyze passes
* No import errors
* No undefined variables
* No duplicate routes
* No duplicate providers
* No duplicate repositories
* No broken navigation
* No regression in Authentication
* No regression in OCR
* No regression in Feed
* No regression in Search
* No regression in AI Matching
* No regression in Notification System

Only complete the task after all validations pass successfully.
