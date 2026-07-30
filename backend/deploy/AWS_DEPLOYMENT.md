# Finder Backend — AWS Deployment (App Runner)

This kit deploys **only** `backend/` to AWS. The Flutter app (`android/`, `ios/`,
`lib/`, `web/`) is not deployed.

## Service choice

**AWS App Runner** (priority #1). Rationale for this workload:

| Option | Verdict |
|---|---|
| **App Runner** | **Chosen.** Managed HTTPS, built-in health check, native auto-deploy on ECR push, supports 4 vCPU / 12 GB — enough for TensorFlow + DeepFace + EasyOCR. |
| Elastic Beanstalk | Works, but more moving parts (EC2, ALB, cert) for no gain here. |
| ECS Fargate | Fallback if you outgrow 12 GB or need a long health-check grace period. |
| EC2 | Last resort; you manage the box. |

Configured at **4 vCPU / 12 GB** specifically to avoid the OOM crashes seen on
smaller tiers. Models are baked into the image (Dockerfile) so the health check
passes on first boot instead of timing out during model download — this was the
exact failure mode on the previous Railway attempts.

## Required environment variables (verified against `app/config.py`)

Only three are actually required — the app verifies JWTs against Supabase, so
there is **no `JWT_SECRET`**, and `SECRET_KEY` / `DATABASE_URL` are unused at
runtime (`DATABASE_URL` is only for the local `setup_database.py` utility).

| Variable | Required | Where to get it |
|---|---|---|
| `SUPABASE_URL` | **Yes** | Supabase → Project Settings → API → Project URL |
| `SUPABASE_ANON_KEY` | **Yes** | Supabase → Project Settings → API → anon/public key |
| `SUPABASE_SERVICE_KEY` | **Yes** | Supabase → Project Settings → API → **service_role** secret (NOT the anon key) |
| `APP_ENV` | Set to `production` (Dockerfile already defaults it) | — |
| `MATCHING_TASK_TIMEOUT` | Optional (`120`, already defaulted in code) | — |
| `HF_TOKEN` | Optional (faster model downloads, avoids rate-limit warning) | huggingface.co → Settings → Tokens |

`SECRET_KEY`, `JWT_SECRET`, `DATABASE_URL` — **not needed at runtime.**

## AWS resources this creates

- 1 ECR repository: `finder-backend`
- 1 IAM role: `finder-apprunner-ecr-access` (lets App Runner pull from ECR)
- 1 App Runner service: `finder-backend` (4 vCPU / 12 GB, port 8000, HTTPS)

## One-command deploy (run on your machine — needs AWS CLI + Docker + creds)

```bash
export SUPABASE_URL="https://<ref>.supabase.co"
export SUPABASE_ANON_KEY="<anon key>"
export SUPABASE_SERVICE_KEY="<service_role secret>"
bash backend/deploy/deploy-apprunner.sh
```

The script prints the Production URL, `/health`, and `/docs` and smoke-tests
`/health` at the end.

## CI/CD (auto-redeploy on push to main)

`.github/workflows/deploy-backend.yml` builds and pushes the image on every push
to `main` under `backend/`; App Runner's `AutoDeploymentsEnabled=true` then
redeploys automatically. Add ONE of these to the GitHub repo secrets:

- **OIDC (recommended):** `AWS_DEPLOY_ROLE_ARN` (an IAM role trusting GitHub OIDC), or
- **Access keys:** `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.

## Post-deploy verification checklist

Run against the printed URL:

```bash
BASE="https://<your-service>.<region>.awsapprunner.com"
curl -i  "$BASE/health"                     # expect HTTP 200
open     "$BASE/docs"                        # Swagger UI loads
curl -i  "$BASE/api/v1/lost/?page=1&limit=1" # expect 401 (auth works) without a token
# With a valid Supabase JWT in $TOKEN:
curl -i -H "Authorization: Bearer $TOKEN" "$BASE/api/v1/lost/?page=1&limit=1"   # 200 (Supabase OK)
curl -i -H "Authorization: Bearer $TOKEN" -F image=@id.jpg "$BASE/api/ocr/extract"  # OCR responds
# Upload + face matching are exercised by creating a report:
curl -i -H "Authorization: Bearer $TOKEN" -F full_name=Test -F age=25 -F gender=Male \
     -F division=Dhaka -F district=Dhaka -F description=test -F image=@face.jpg "$BASE/api/v1/lost/"  # 201 (upload + face embedding)
```

## Database prerequisite (once, in Supabase SQL editor)

The runtime needs the full schema. If not already applied, run
`FIX_MISSING_TABLES.sql` (person_matches, notification columns, chat tables,
realtime) and confirm the notification unique index is non-partial.
