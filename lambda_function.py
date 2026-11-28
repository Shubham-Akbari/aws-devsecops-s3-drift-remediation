import json
import os
import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
sns = boto3.client("sns")

TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]

SECURE_CONFIG = {
    "BlockPublicAcls": True,
    "IgnorePublicAcls": True,
    "BlockPublicPolicy": True,
    "RestrictPublicBuckets": True,
}


def lambda_handler(event, context):
    detail = event.get("detail", {})
    event_name = detail.get("eventName")
    bucket = detail.get("requestParameters", {}).get("bucketName")
    identity = detail.get("userIdentity", {})
    actor = identity.get("arn") or identity.get("principalId", "Unknown")

    if not bucket:
        print("No bucket name found in event, exiting.")
        return {"status": "ignored"}

    # Loop guard: ignore changes made by this Lambda itself
    if "RemediateS3PublicAccess" in actor:
        print("Change made by remediation function, skipping.")
        return {"status": "skipped-self"}

    # If it was a Put and all four settings are already True, nothing to fix
    if event_name == "PutBucketPublicAccessBlock":
        cfg = detail.get("requestParameters", {}).get(
            "PublicAccessBlockConfiguration", {}
        )
        if all(str(cfg.get(k)).lower() == "true" for k in SECURE_CONFIG):
            print("Configuration is secure, no drift.")
            return {"status": "no-drift"}

    try:
        s3.put_public_access_block(
            Bucket=bucket,
            PublicAccessBlockConfiguration=SECURE_CONFIG,
        )
        status = "SUCCESS - Block Public Access re-enabled"
    except ClientError as e:
        status = f"FAILED - {e.response['Error']['Message']}"

    message = (
        "S3 PUBLIC ACCESS DRIFT DETECTED\n\n"
        f"Bucket: {bucket}\n"
        f"Event: {event_name}\n"
        f"Actor: {actor}\n"
        f"Time: {detail.get('eventTime')}\n"
        f"Remediation Status: {status}\n"
    )

    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=f"[SECURITY] S3 Public Access drift on {bucket}",
        Message=message,
    )

    print(message)
    return {"status": status}
