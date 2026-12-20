"""Quick check that Amazon Bedrock works from this laptop before recording.

    python check_bedrock.py

Needs AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and AWS_REGION (us-east-1) set, and access to the model in
the Bedrock console. Uses the same Strands BedrockModel as the dispatcher agent.
"""
import os
import sys

from strands import Agent
from strands.models import BedrockModel

model_id = os.environ.get("BK_BEDROCK_MODEL", "us.amazon.nova-2-lite-v1:0").split(",")[0].strip()
region = os.environ.get("AWS_REGION", "us-east-1")
print(f"Calling Amazon Bedrock: model {model_id} in {region} ...")
try:
    agent = Agent(model=BedrockModel(model_id=model_id, region_name=region, temperature=0.1), callback_handler=None)
    reply = agent("Reply with exactly: Bedrock is working")
    print("OK:", str(reply).strip())
except Exception as e:
    print("FAILED:", e)
    print("\nCommon fixes:\n- 'Unable to locate credentials': set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in this window"
          "\n- 'AccessDenied' or 'don't have access': open Bedrock > Model catalog in us-east-1 and enable the model"
          "\n- 'ValidationException ... model identifier': try BK_BEDROCK_MODEL=global.amazon.nova-2-lite-v1:0")
    sys.exit(1)
