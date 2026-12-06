# Evidence

| File | What it shows |
|---|---|
| `sample-report.txt` | The report Claude produced and SNS emailed, already redacted |
| `01-deploy.png` | `sam deploy` ending with "Successfully created/updated stack - log-analyzer" |
| `02-lambda-functions.png` | Both functions in the Lambda console, Python 3.13 |
| `03-raw-logs.png` | CloudWatch log stream before redaction (the secrets in it are fake test data) |
| `04-report-email.png` | The report email in the inbox |
| `05-teardown-check.png` | Teardown check commands all returning empty lists |

Screenshots are added from the original run. Before adding one, check it shows no real account ID, API key, password or card number.
