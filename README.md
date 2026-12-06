# AI AWS Log Analyzer

A serverless tool that reads recent errors from **CloudWatch Logs**, removes secrets and personal data, asks **Claude** to explain the errors, and **emails** a plain-English report every morning.

Built, tested end to end on AWS (ap-south-1, Mumbai) and torn down on **21 October 2026**. Total cost: under one cent.

## Architecture

```mermaid
flowchart TD
    S[EventBridge Scheduler<br/>daily 08:30 IST] --> A[Analyzer Lambda<br/>Python 3.13]
    D[Demo app Lambda<br/>writes test errors] --> L[(CloudWatch Logs<br/>7-day retention)]
    A -- Logs Insights query --> L
    A --> R[Redact IPs, emails,<br/>keys, passwords]
    P[(SSM Parameter Store<br/>API key, SecureString)] --> A
    R --> C[Claude API<br/>claude-haiku-5-5]
    C --> N[SNS topic]
    N --> E[Email report]
```

Deployed with **AWS SAM** (CloudFormation): one `sam deploy` creates everything, one `sam delete` removes it.

## How it works

1. **EventBridge Scheduler** starts the analyzer once a day.
2. The analyzer runs a **CloudWatch Logs Insights** query for `ERROR`, `WARNING`, `Exception`, `timed out` and `refused` lines from the last 24 hours.
3. It **redacts** IP addresses, emails, `sk-` and `AKIA` keys, and passwords or tokens, *before* anything leaves AWS.
4. It reads the Anthropic key from **Parameter Store** and asks **Claude** to group the errors, explain likely causes and suggest fixes.
5. **SNS** emails the report.

A small demo Lambda plays an "order service" and logs a realistic mix of errors, including fake secrets, so the redaction can be proven.

## Evidence

| What | Result |
|---|---|
| Errors found | 21 error and warning lines from 3 demo runs |
| Report | 6 error groups, each with cause, fix and severity, plus top 3 next steps: [`evidence/sample-report.txt`](evidence/sample-report.txt) |
| Redaction, before | Raw log: `host=10.0.3.17 ... password=hunter2`, `user rahul@example.com with token sk-test-...` |
| Redaction, after | Report: `host=[REDACTED_IP]`, `user [REDACTED_EMAIL] with token [REDACTED_KEY]`, password removed |
| Tokens | 3,809 input, 3,003 output on `claude-haiku-5-5` |
| Delivery | Report arrived by email through SNS |
| Teardown | All check commands returned empty lists (Lambda, log groups, SNS, Parameter Store, stacks) |

Screenshots from the run (deploy, Lambda console, raw logs, email, teardown check) go in [`evidence/`](evidence/); the list is in [`evidence/README.md`](evidence/README.md).

## Security design

- **Least privilege:** the analyzer can start a query on **one** log group, read **one** parameter, and publish to **one** topic. Nothing else.
- **No secrets in code:** the API key lives encrypted in Parameter Store (free) rather than Secrets Manager ($0.40 per secret per month).
- **Redaction before the AI call:** logs often hold tokens, emails and IPs, so they are masked first.
- **Prompt-injection aware:** the system prompt tells Claude that log lines are untrusted data.
- **Cost guards:** 7-day log retention, max 200 lines and 40,000 characters per run, no VPC or NAT gateway.

## Troubleshooting (real issues from the build)

| Issue | How it was found | Cause | Fix |
|---|---|---|---|
| First deploy rolled back (`ROLLBACK_COMPLETE`) | `aws cloudformation describe-stack-events`, filtered to `CREATE_FAILED` | The analyzer reserved 1 unit of Lambda concurrency, but the account limit was 10 and AWS requires all 10 to stay unreserved | Removed `ReservedConcurrentExecutions`, deleted the failed stack, redeployed |
| Analyzer failed with `FunctionError: Unhandled` | `cat report.json`, then `aws logs tail` on the analyzer log group | `ParameterNotFound`: the API key had not been saved | Saved the key with the commands run separately; no redeploy needed |
| Report cut off mid-sentence | Output tokens were exactly 3,000, the `max_tokens` cap | The model counts its internal reasoning toward the output limit | Raised the cap to 6,000; the next report completed at 3,003 tokens |

The second failure also proved the rest of the pipeline: the analyzer had already found the 21 lines before it failed, so the log permissions and the query worked.

## Cost

| Item | Cost |
|---|---|
| Claude (2 successful runs) | about $0.004 in total, about $0.002 per run |
| Lambda, Logs Insights, SNS, Scheduler, Parameter Store | $0.00 (within free allowances for a demo) |

## Deploy (AWS CloudShell, ap-south-1)

```bash
# 1. Store the API key without showing it on screen
read -s -p "Paste Anthropic API key: " KEY && echo
aws ssm put-parameter --name /log-analyzer/anthropic-api-key --type SecureString --value "$KEY" --region ap-south-1
unset KEY

# 2. Build and deploy
sam build
sam deploy --stack-name log-analyzer --region ap-south-1 --resolve-s3 \
  --capabilities CAPABILITY_IAM --parameter-overrides NotificationEmail=you@example.com

# 3. Confirm the SNS subscription email, then create errors and run the analyzer
aws lambda invoke --function-name log-analyzer-demo-app --region ap-south-1 demo.json
aws lambda invoke --function-name log-analyzer --region ap-south-1 --cli-read-timeout 180 report.json
```

## Teardown

```bash
sam delete --stack-name log-analyzer --region ap-south-1 --no-prompts
aws ssm delete-parameter --name /log-analyzer/anthropic-api-key --region ap-south-1
# Check that nothing is left: each should print []
aws lambda list-functions --region ap-south-1 --query "Functions[].FunctionName"
aws logs describe-log-groups --region ap-south-1 --log-group-name-prefix /aws/lambda/log-analyzer --query "logGroups[].logGroupName"
aws ssm describe-parameters --region ap-south-1 --query "Parameters[].Name"
```

Then empty and delete the `aws-sam-cli-managed-default` S3 bucket and stack, and revoke the API key in the Claude Console.

## Tests

Offline tests check the redaction and the demo app with no AWS account or API key:

```bash
python3 -m pip install pytest
python3 -m pytest -q tests
```

GitHub Actions runs these tests and `cfn-lint` on the SAM template on every push.

## Repository layout

| Path | Purpose |
|---|---|
| `template.yaml` | SAM template: both Lambdas, log groups, SNS topic, schedule, IAM policy |
| `analyzer/app.py` | Query, redact, call Claude, email |
| `demo_app/app.py` | Demo order service that writes test errors (all secrets in it are fake) |
| `tests/` | Offline unit tests |
| `evidence/` | Sample report and screenshots from the real run |

## Trade-offs

- **Reliability:** a daily batch is simple and cheap, but errors wait up to 24 hours. A CloudWatch alarm or subscription filter would react in minutes, at higher cost and complexity.
- **Security vs. insight:** redaction protects data, but over-masking can hide useful context such as which host failed. The patterns are kept narrow for that reason.
- **Cost:** Parameter Store instead of Secrets Manager saves money but has no automatic key rotation.
- **Operability:** one SAM stack makes deploy and teardown one command each.

## How this was built

Designed and deployed by Ammar Desai in AWS CloudShell, with the code written alongside Claude. This repository was assembled afterwards from the deployed code and the recorded results; the stack itself was torn down to keep cost at zero.
