You are a Principal Flutter Engineer, Senior Dio Networking Expert, FastAPI Integration Specialist, and Debugging Expert.

Your task is to identify and fix ONLY the root cause of the Flutter networking issue.

## IMPORTANT

Do NOT rewrite the project.

Do NOT refactor the architecture.

Do NOT modify UI.

Do NOT modify FastAPI business logic.

Do NOT modify repositories unless absolutely necessary.

Do NOT change API endpoints.

Do NOT change authentication flow.

Do NOT introduce new packages.

Do NOT break any existing feature.

Fix ONLY the actual bug.

---

## VERIFIED FACTS

Backend is running correctly.

Uvicorn:

```
0.0.0.0:8000
```

Health endpoint:

```
GET /health
200 OK
```

Backend receives requests:

```
GET /api/v1/lost/
200

GET /api/v1/found/
200

GET /api/v1/documents/lost
200

GET /api/v1/documents/found
200

GET /api/v1/notification/
200
```

Flutter logs:

```
DioClient: Attaching token
```

Authorization header is correctly attached.

Backend authentication works.

Backend business logic has already been verified.

Project Health:

100/100

Backend is production-ready.

---

## ACTUAL PROBLEM

Flutter shows:

```
DioException [connection timeout]
Something went wrong
```

even though the backend has already completed the request successfully.

Backend logs clearly prove that the requests return HTTP 200.

Therefore this is NOT a backend timeout.

The bug is somewhere inside the Flutter networking layer.

---

## YOUR JOB

Inspect the entire Flutter networking stack.

Especially inspect:

* DioClient
* Dio interceptors
* BaseOptions
* Base URL
* Timeout configuration
* Redirect handling
* CORS handling (Flutter Web)
* Error interceptor
* Exception wrapping
* Repository layer
* API response parsing

Find the REAL root cause.

---

## VERY IMPORTANT

If the interceptor is hiding the original DioException,
fix ONLY that.

If the timeout is fake,
fix ONLY that.

If a redirect is converted into a timeout,
fix ONLY that.

If response parsing throws the timeout,
fix ONLY that.

If DioException is recreated incorrectly,
fix ONLY that.

Do NOT guess.

Trace the request from:

Flutter Widget

↓

Repository

↓

Dio

↓

Interceptor

↓

HTTP

↓

Response

↓

Parser

↓

Widget

Find the exact line where the original exception is lost.

---

## DO NOT

Do NOT increase timeout unless it is proven necessary.

Do NOT rewrite repositories.

Do NOT modify backend.

Do NOT change API routes.

Do NOT add retry logic.

Do NOT change authentication.

Do NOT change UI.

Do NOT make unnecessary improvements.

Only fix the confirmed bug.

---

## OUTPUT

1. Explain the exact root cause.

2. Show the exact file.

3. Show the exact line.

4. Explain why the timeout is being reported incorrectly.

5. Provide the minimal patch.

6. Ensure zero regressions.

7. Ensure every existing feature continues working exactly as before.

Return only the minimal production-ready fix.
