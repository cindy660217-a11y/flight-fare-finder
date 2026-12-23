"""flight-parser-wrapper: scheduled by EventBridge, starts one flight-parser per configured route."""
import json
import os

import boto3

s3 = boto3.client("s3", region_name="us-east-1")
lambda_client = boto3.client("lambda", region_name="us-east-1")


def handler(event, context):
    config = s3.get_object(Bucket=os.environ["CONFIG_BUCKET"], Key="flight-routes.json")
    routes = json.loads(config["Body"].read())
    started = []
    for item in routes:
        route = f"{item['origin']}-{item['destination']}"
        lambda_client.invoke(
            FunctionName="flight-parser",
            InvocationType="Event",
            Payload=json.dumps({"origin": item["origin"], "destination": item["destination"], "route": route}),
        )
        started.append(route)
    print("started", started)
    return {"started": started}
