from aws_cdk import (
    Stack, Duration, aws_codebuild as codebuild, aws_iam as iam,
    aws_stepfunctions as sfn, aws_stepfunctions_tasks as tasks
)
from constructs import Construct

class PipelineStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, bucket, distribution, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        project = codebuild.Project(self, "SiteSyncBuild",
            environment=codebuild.BuildEnvironment(build_image=codebuild.LinuxBuildImage.STANDARD_7_0),
            build_spec=codebuild.BuildSpec.from_object({
                "version": "0.2",
                "phases": {
                    "install": {"commands": ["pip install awscli"]},
                    "build": {
                        "commands": [
                            "aws s3 sync site s3://$BUCKET_NAME --delete",
                            "aws cloudfront create-invalidation --distribution-id $DISTRIBUTION_ID --paths '/*'"
                        ]
                    }
                }
            }),
            environment_variables={
                "BUCKET_NAME": codebuild.BuildEnvironmentVariable(value=bucket.bucket_name),
                "DISTRIBUTION_ID": codebuild.BuildEnvironmentVariable(value=distribution.distribution_id)
            }
        )

        bucket.grant_read_write(project)
        project.add_to_role_policy(iam.PolicyStatement(
            actions=["cloudfront:CreateInvalidation"],
            resources=["*"]
        ))

        start = tasks.CodeBuildStartBuild(self, "StartSync", project=project)
        wait = sfn.Wait(self, "ShortWait", time=sfn.WaitTime.duration(Duration.seconds(5)))
        succeed = sfn.Succeed(self, "Done")

        definition = start.next(wait).next(succeed)
        sfn.StateMachine(self, "ResumeSyncStateMachine", definition=definition, timeout=Duration.minutes(30))
