# ROLE

You are a Senior Flutter QA Automation Engineer and End-to-End Testing Expert.

Your task is to create a complete automated End-to-End (E2E) testing suite for my Flutter application.

The application already exists.

Do NOT modify any production code.

Only create the testing infrastructure and automated tests.

---

# PROJECT

AI-Powered Lost & Found System

Frontend:

* Flutter

Backend:

* FastAPI

Authentication:

* Supabase Auth

Database:

* Supabase PostgreSQL

Storage:

* Supabase Storage

AI

* OCR
* Face Recognition
* Matching Engine

---

# GOAL

I want to run

```bash
flutter test integration_test
```

or

```bash
flutter drive
```

or

```bash
flutter test -d chrome integration_test
```

and automatically verify that every major feature works correctly in Chrome.

No manual clicking should be required.

---

# CREATE

Configure the project for Flutter Integration Testing.

Create everything required.

* integration_test/
* test_driver/ (if required)
* helper utilities
* test data
* reusable login helper
* reusable navigation helper

---

# AUTOMATICALLY TEST

## Authentication

* Launch app
* Login with test account
* Verify dashboard opens
* Logout
* Login again

---

## Lost Person

Create Lost Person Report

Fill every field

Upload test image

Submit

Verify success

Verify report appears

---

## Found Person

Create Found Person Report

Upload image

Submit

Verify success

---

## Lost Document

Upload NID image

Verify OCR automatically fills

* Document Type
* Owner Name
* Document Number

Submit

Verify report created

---

## Found Document

Same workflow

---

## Matching

Trigger

POST /match/person

Verify

Top Matches shown

Verify score

Verify match level

---

## Match Confirmation

Confirm match

Verify success message

Verify backend response

---

## Notifications

Open Notifications

Verify list

Mark Read

Refresh

Verify unread count changes

---

## Profile

Open profile

Update profile

Save

Reload

Verify updated values

---

## Search

Search reports

Verify results

---

## Feed

Verify reports load

Pull to refresh

Verify no crash

---

## Error Handling

No internet

Server unavailable

Expired JWT

Invalid image

Large image

Unsupported file

Verify proper dialogs

---

# API VALIDATION

Verify every request

returns expected status code.

200

201

400

401

404

422

500

Verify error dialogs.

---

# PERFORMANCE

Measure

App startup

Navigation

Report creation

OCR response

Matching response

---

# SCREENSHOT

Automatically capture screenshots when a test fails.

Store them in

test_results/

---

# REPORT

Generate

JUnit XML

HTML Report

Summary

Including

Passed

Failed

Skipped

Execution time

---

# REQUIREMENTS

Use Flutter integration_test package.

Support Chrome.

Support Android.

Support Windows.

Tests must be reusable.

No duplicated code.

Use Page Object Pattern.

Use helper methods.

---

# OUTPUT

Generate the complete testing infrastructure.

After completion I should only need to run

flutter test -d chrome integration_test

and the entire application should automatically:

* Launch
* Login
* Navigate
* Upload images
* Call FastAPI
* Verify Supabase
* Verify OCR
* Verify Matching
* Verify Notifications
* Verify Profile
* Verify Logout

Finally generate a detailed HTML and JUnit report showing every passed and failed feature.

Do not modify production source code.
Only create the automated testing suite.
