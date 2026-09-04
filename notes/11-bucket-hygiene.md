# Bucket Hygiene

## 1. Separate access keys per consumer

Object-storage credentials are separated by consumer.

```text
Airflow → Airflow access key
Spark   → Spark access key


Access-key rotation

A credential must not be revoked before its replacement is ready.

Rotation procedure
1. Create the replacement key
        ↓
2. Store the new secret securely
        ↓
3. Update the consumer to use the new key
        ↓
4. Test the pipeline
        ↓
5. Revoke the old key

When the object-storage provider supports overlapping active credentials, keep the old credential active while the new one is being deployed and verified.

Example:

Before:
Airflow → Key A

During rotation:
Airflow → Key A
Airflow → Key B

After successful verification:
Airflow → Key B
Key A   → revoked

With separated consumer credentials, only the affected consumer needs to be rotated.

Example:

Airflow → Airflow Key A
Spark   → Spark Key B

If Spark's key must be rotated:

Spark:
Key B → New Spark Key → test → revoke Key B

Airflow:
Key A → unchanged
Rotation principle

Create replacement → switch consumer → verify → revoke old credential.

This avoids intentionally creating a gap where the running pipeline has no valid credential.


Save and exit.

### 2. Generate the **actual scan evidence**

Run this from the **project root**:

```bash
docker run --rm \
  -v "$(pwd):/repo" \
  ghcr.io/gitleaks/gitleaks:latest \
  detect --source=/repo --verbose \
  > evidence/gitleaks-scan.txt 2>&1

Then check the exit code:

echo $?

