# Automated S3 Public Access Drift Detection & Remediation

A real-time DevSecOps guardrail on AWS. When someone disables or deletes **S3 Block Public Access** on any bucket, the change is detected within a minute or two, **automatically reverted**, and the security team receives an **incident email**.

**Services:** AWS CloudTrail · Amazon EventBridge · AWS Lambda (Python) · Amazon SNS · IAM · CloudWatch Logs

![Architecture](docs/images/00-architecture.png)

## How it works

1. A user (or script) calls `PutBucketPublicAccessBlock` or `DeleteBucketPublicAccessBlock`.
2. **CloudTrail** records the management event.
3. An **EventBridge** rule matches the API call (see [`event-pattern.json`](event-pattern.json)).
4. The rule invokes the **Lambda** function ([`lambda_function.py`](lambda_function.py)).
5. Lambda sets all four Block Public Access settings back to `True`:
   `BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets`.
6. Lambda publishes an **SNS** alert with the bucket name, actor, event, time and remediation status.

## Design highlights

- **Least privilege:** the Lambda role only gets two S3 Block Public Access actions and `sns:Publish` on one topic ([`iam-policy.json`](iam-policy.json)).
- **Loop guard:** events caused by the remediation function itself are ignored, otherwise the fix would re-trigger the rule forever.
- **Idempotent:** if all four settings are already `True`, nothing changes and no alert is sent.
- **Auditable:** a multi-region trail keeps read and write management events in S3.

## Repository contents

| File | Purpose |
|---|---|
| `lambda_function.py` | Remediation and alert logic |
| `iam-policy.json` | Inline policy for the Lambda execution role (replace `REGION` and `ACCOUNT_ID`) |
| `event-pattern.json` | EventBridge rule pattern |
| `REPORT.md` | Full project report |
| `docs/images/` | Architecture diagram and console screenshots |

## Deploy (summary)

1. **CloudTrail:** create trail `DevSecOpsAuditTrail` with management events (Read + Write) and a new S3 log bucket.
2. **SNS:** create Standard topic `DevSecOpsIncidentAlerts`, add an email subscription and confirm it.
3. **Lambda:** create `RemediateS3PublicAccess` (Python 3.12), paste `lambda_function.py`, attach `iam-policy.json` as an inline policy, set environment variable `SNS_TOPIC_ARN`, then Deploy.
4. **EventBridge:** create rule `DetectS3PublicAccessChange` on the default bus with `event-pattern.json`, target = the Lambda function.
5. Keep CloudTrail, SNS, Lambda and EventBridge in the **same Region**.

Detailed steps and test procedure are in [`REPORT.md`](REPORT.md).

## Screenshots

| | |
|---|---|
| CloudTrail trail | ![CloudTrail](docs/images/01-cloudtrail-trail.png) |
| SNS subscription (pending) | ![SNS pending](docs/images/02-sns-subscription-pending.png) |
| SNS subscription (confirmed) | ![SNS confirmed](docs/images/03-sns-subscription-confirmed.png) |
| Lambda function | ![Lambda](docs/images/04-lambda-function-created.png) |
| EventBridge rule | ![EventBridge](docs/images/05-eventbridge-rule-created.png) |

Account IDs and email addresses were blurred in the screenshots.

## Clean up

Empty and delete the test bucket, then delete the EventBridge rule, Lambda function (plus its log group and IAM role), SNS subscription and topic, the CloudTrail trail and the CloudTrail log bucket.

## Disclaimer

Built as a learning project in a personal AWS account. Review IAM scope and alerting before using in production.
