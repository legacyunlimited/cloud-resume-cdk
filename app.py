
import os
import aws_cdk as cdk
from infrastructure.website_stack import WebsiteStack
from infrastructure.pipeline_stack import PipelineStack
from infrastructure.apprunner_stack import AppRunnerStack  

app = cdk.App()

site = WebsiteStack(
    app, "CloudResume-WebsiteStack",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

PipelineStack(
    app, "CloudResume-PipelineStack",
    bucket=site.bucket,
    distribution=site.distribution,
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

AppRunnerStack(  # <-- add this block
    app, "CloudResume-AppRunnerStack",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

app.synth()
