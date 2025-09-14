from aws_cdk import (
    Stack, Duration,
    aws_ecr as ecr,
    aws_codebuild as codebuild,
    aws_iam as iam,
    aws_apprunner as apprunner,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
)
from constructs import Construct

class AppRunnerStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ECR repository
        repo = ecr.Repository(self, "ResumeRepo")

        # CodeBuild to build & push container image from local repo (Dockerfile at project root)
        build = codebuild.Project(self, "BuildImage",
            environment=codebuild.BuildEnvironment(privileged=True, build_image=codebuild.LinuxBuildImage.STANDARD_7_0),
            build_spec=codebuild.BuildSpec.from_object({
                "version": "0.2",
                "phases": {
                    "pre_build": {
                        "commands": [
                            "aws --version",
                            "ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)",
                            "REGION=${AWS_DEFAULT_REGION}",
                            f"REPO_URI={repo.repository_uri}",
                            "aws ecr get-login-password | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"
                        ]
                    },
                    "build": {
                        "commands": [
                            "IMAGE_TAG=latest",
                            "docker build -t $REPO_URI:$IMAGE_TAG .",
                            "docker push $REPO_URI:$IMAGE_TAG"
                        ]
                    }
                }
            })
        )
        repo.grant_pull_push(build)

        # App Runner service pulls from ECR, auto-deploy on new image tag
        service = apprunner.CfnService(self, "ResumeAppRunner",
            source_configuration=apprunner.CfnService.SourceConfigurationProperty(
                authentication_configuration=apprunner.CfnService.AuthenticationConfigurationProperty(
                    access_role_arn=build.role.role_arn  # reuse CodeBuild role for ECR access
                ),
                image_repository=apprunner.CfnService.ImageRepositoryProperty(
                    image_identifier=f"{repo.repository_uri}:latest",
                    image_repository_type="ECR",
                    image_configuration=apprunner.CfnService.ImageConfigurationProperty(
                        port="80"
                    )
                ),
                auto_deployments_enabled=True
            ),
            health_check_configuration=apprunner.CfnService.HealthCheckConfigurationProperty(
                path="/", protocol="HTTP", healthy_threshold=1, unhealthy_threshold=3, interval=10, timeout=5
            ),
            instance_configuration=apprunner.CfnService.InstanceConfigurationProperty(cpu="0.25 vCPU", memory="0.5 GB")
        )

        # Allow App Runner to pull image (ECR permissions)
        build.add_to_role_policy(iam.PolicyStatement(
            actions=["ecr:GetAuthorizationToken","ecr:BatchCheckLayerAvailability","ecr:GetDownloadUrlForLayer","ecr:BatchGetImage"],
            resources=["*"]
        ))

        # Simple Step Functions: Start build -> Done (rebuilds & triggers App Runner auto-deploy)
        start = tasks.CodeBuildStartBuild(self, "BuildAndPush", project=build)
        chain = start.next(sfn.Succeed(self, "Done"))
        sfn.StateMachine(self, "AppRunnerPipeline", definition_body=sfn.DefinitionBody.from_chainable(chain), timeout=Duration.minutes(30))

        self.repo = repo
        self.build = build
        self.service = service
