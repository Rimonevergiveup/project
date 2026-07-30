#!/usr/bin/env bash
# =============================================================================
# Finder backend -> AWS App Runner  (one-command deploy)
#
# Chosen service: AWS App Runner (priority #1). It provides managed HTTPS, a
# built-in health check, and native auto-deploy on ECR push. Configured at
# 4 vCPU / 12 GB to accommodate TensorFlow + PyTorch + EasyOCR + DeepFace and
# avoid OOM. Models are baked into the image (see Dockerfile) so the health
# check passes on first boot.
#
# PREREQUISITES (on the machine that runs this — NOT inside the AI sandbox):
#   * AWS CLI v2 installed and `aws configure` done (or env credentials set)
#   * Docker installed and running
#   * An IAM user/role allowed to use: ECR, App Runner, IAM (create role)
#   * Run from the repo root or from backend/ — the script cd's to its own dir
#
# USAGE:
#   export SUPABASE_URL="https://<ref>.supabase.co"
#   export SUPABASE_ANON_KEY="sb_publishable_..."
#   export SUPABASE_SERVICE_KEY="<service_role secret from Supabase>"
#   bash deploy/deploy-apprunner.sh
# =============================================================================
set -euo pipefail

# ----- Config (override via environment) -------------------------------------
AWS_REGION="${AWS_REGION:-us-east-1}"
APP_NAME="${APP_NAME:-finder-backend}"
ECR_REPO="${ECR_REPO:-finder-backend}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
APPRUNNER_CPU="${APPRUNNER_CPU:-4 vCPU}"       # OOM-safe for TF+DeepFace
APPRUNNER_MEMORY="${APPRUNNER_MEMORY:-12 GB}"
CONTAINER_PORT="${CONTAINER_PORT:-8000}"        # matches Dockerfile ENV PORT / run.py
ACCESS_ROLE_NAME="${ACCESS_ROLE_NAME:-finder-apprunner-ecr-access}"

# ----- Required app secrets --------------------------------------------------
: "${SUPABASE_URL:?Set SUPABASE_URL}"
: "${SUPABASE_ANON_KEY:?Set SUPABASE_ANON_KEY}"
: "${SUPABASE_SERVICE_KEY:?Set SUPABASE_SERVICE_KEY (service_role secret, NOT the anon key)}"

cd "$(dirname "$0")/.."   # -> backend/
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
ECR_URI="${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}"
echo ">> Account ${ACCOUNT_ID} | region ${AWS_REGION} | image ${ECR_URI}:${IMAGE_TAG}"

# ----- 1. ECR repository -----------------------------------------------------
aws ecr describe-repositories --repository-names "$ECR_REPO" --region "$AWS_REGION" >/dev/null 2>&1 \
  || aws ecr create-repository --repository-name "$ECR_REPO" --region "$AWS_REGION" \
       --image-scanning-configuration scanOnPush=true >/dev/null
echo ">> ECR repo ready"

# ----- 2. Build & push (linux/amd64 — App Runner requires amd64) --------------
aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin "${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
docker build --platform linux/amd64 -t "${ECR_URI}:${IMAGE_TAG}" .
docker push "${ECR_URI}:${IMAGE_TAG}"
echo ">> Image pushed"

# ----- 3. App Runner ECR access role -----------------------------------------
if ! aws iam get-role --role-name "$ACCESS_ROLE_NAME" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ACCESS_ROLE_NAME" \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"build.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$ACCESS_ROLE_NAME" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess >/dev/null
  echo ">> Waiting for IAM role to propagate..."; sleep 12
fi
ACCESS_ROLE_ARN="$(aws iam get-role --role-name "$ACCESS_ROLE_NAME" --query Role.Arn --output text)"

# ----- 4. Create or update the App Runner service ----------------------------
SRC_CONFIG=$(cat <<JSON
{
  "ImageRepository": {
    "ImageIdentifier": "${ECR_URI}:${IMAGE_TAG}",
    "ImageRepositoryType": "ECR",
    "ImageConfiguration": {
      "Port": "${CONTAINER_PORT}",
      "RuntimeEnvironmentVariables": {
        "APP_ENV": "production",
        "SUPABASE_URL": "${SUPABASE_URL}",
        "SUPABASE_ANON_KEY": "${SUPABASE_ANON_KEY}",
        "SUPABASE_SERVICE_KEY": "${SUPABASE_SERVICE_KEY}",
        "MATCHING_TASK_TIMEOUT": "120"
      }
    }
  },
  "AutoDeploymentsEnabled": true,
  "AuthenticationConfiguration": { "AccessRoleArn": "${ACCESS_ROLE_ARN}" }
}
JSON
)
HEALTH='{"Protocol":"HTTP","Path":"/health","Interval":10,"Timeout":10,"HealthyThreshold":1,"UnhealthyThreshold":5}'
INSTANCE="{\"Cpu\":\"${APPRUNNER_CPU}\",\"Memory\":\"${APPRUNNER_MEMORY}\"}"

EXISTING_ARN="$(aws apprunner list-services --region "$AWS_REGION" \
  --query "ServiceSummaryList[?ServiceName=='${APP_NAME}'].ServiceArn | [0]" --output text 2>/dev/null || echo None)"

if [ "$EXISTING_ARN" = "None" ] || [ -z "$EXISTING_ARN" ]; then
  echo ">> Creating App Runner service ${APP_NAME} (${APPRUNNER_CPU} / ${APPRUNNER_MEMORY})"
  SERVICE_ARN="$(aws apprunner create-service --region "$AWS_REGION" \
     --service-name "$APP_NAME" \
     --source-configuration "$SRC_CONFIG" \
     --instance-configuration "$INSTANCE" \
     --health-check-configuration "$HEALTH" \
     --query Service.ServiceArn --output text)"
else
  echo ">> Updating existing service ${EXISTING_ARN}"
  SERVICE_ARN="$EXISTING_ARN"
  aws apprunner update-service --region "$AWS_REGION" --service-arn "$SERVICE_ARN" \
     --source-configuration "$SRC_CONFIG" --instance-configuration "$INSTANCE" \
     --health-check-configuration "$HEALTH" >/dev/null || \
     aws apprunner start-deployment --region "$AWS_REGION" --service-arn "$SERVICE_ARN" >/dev/null
fi

echo ">> Waiting for service to reach RUNNING (first build bakes/pulls a large image; allow 10-20 min)..."
for i in $(seq 1 60); do
  STATUS="$(aws apprunner describe-service --region "$AWS_REGION" --service-arn "$SERVICE_ARN" --query Service.Status --output text)"
  echo "   [$i] status=$STATUS"
  [ "$STATUS" = "RUNNING" ] && break
  case "$STATUS" in CREATE_FAILED|DELETE_FAILED|*FAILED) echo "!! Service entered $STATUS — check App Runner logs in the console"; exit 1;; esac
  sleep 20
done

URL="https://$(aws apprunner describe-service --region "$AWS_REGION" --service-arn "$SERVICE_ARN" --query Service.ServiceUrl --output text)"
echo "=================================================================="
echo " Production URL : ${URL}"
echo " Health         : ${URL}/health"
echo " Swagger        : ${URL}/docs"
echo "=================================================================="

# ----- 5. Smoke test ---------------------------------------------------------
echo ">> Smoke testing /health ..."
curl -fsS "${URL}/health" && echo "  <- /health OK" || echo "  !! /health did not return 200 yet"
