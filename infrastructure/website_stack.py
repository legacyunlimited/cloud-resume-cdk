from aws_cdk import (
    Stack, aws_s3 as s3, aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins, aws_iam as iam,
    aws_s3_deployment as s3deploy, RemovalPolicy
)
from constructs import Construct

class WebsiteStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        bucket = s3.Bucket(self, "ResumeBucket",
            versioned=False,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True
        )

        oai = cloudfront.OriginAccessIdentity(self, "OAI")
        bucket.add_to_resource_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject"],
                resources=[f"{bucket.bucket_arn}/*"],
                principals=[iam.CanonicalUserPrincipal(
                    oai.cloud_front_origin_access_identity_s3_canonical_user_id
                )]
            )
        )

        distribution = cloudfront.Distribution(self, "ResumeDistribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3Origin(bucket, origin_access_identity=oai),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS
            ),
            default_root_object="index.html"
        )

        s3deploy.BucketDeployment(self, "DeploySite",
            sources=[s3deploy.Source.asset("site")],
            destination_bucket=bucket,
            distribution=distribution,
            distribution_paths=["/*"]
        )

        self.bucket = bucket
        self.distribution = distribution
