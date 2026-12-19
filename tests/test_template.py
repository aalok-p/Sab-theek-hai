"""Person A: SAM template, samconfig and schedule seeding structural checks.

No AWS CLI or SAM CLI is available offline, so these tests parse template.yaml
with a CloudFormation-aware YAML loader and assert the properties that matter.
"""

import importlib
import json
import re
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "template.yaml"
SAMCONFIG_PATH = ROOT / "samconfig.toml"


class Tagged:
    """A CloudFormation intrinsic function (!Ref, !Sub, !GetAtt, ...)."""

    def __init__(self, tag, value):
        self.tag = tag
        self.value = value

    def __repr__(self):
        return f"!{self.tag} {self.value!r}"

    def __eq__(self, other):
        return isinstance(other, Tagged) and (self.tag, self.value) == (other.tag, other.value)

    def __hash__(self):
        return hash((self.tag, self.value))


class CfnLoader(yaml.SafeLoader):
    pass


def _construct_tag(loader, tag_suffix, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return Tagged(tag_suffix, value)


CfnLoader.add_multi_constructor("!", _construct_tag)


def _flat(value):
    if isinstance(value, Tagged):
        return f"!{value.tag} {_flat(value.value)}"
    if isinstance(value, dict):
        return " ".join(f"{key}: {_flat(item)}" for key, item in value.items())
    if isinstance(value, list):
        return " ".join(_flat(item) for item in value)
    return str(value)


def _is_tag(value, tag, needle=None):
    if not isinstance(value, Tagged) or value.tag != tag:
        return False
    return needle is None or _flat(value.value) == needle


@pytest.fixture(scope="module")
def template():
    return yaml.load(TEMPLATE_PATH.read_text(), Loader=CfnLoader)


@pytest.fixture(scope="module")
def resources(template):
    return template["Resources"]


def test_template_has_both_parts_of_the_stack(resources):
    expected = {
        "AgentLayer",
        "ParentsTable",
        "ContactsTable",
        "CheckinsTable",
        "AlertsTable",
        "UpdatesTable",
        "AudioBucket",
        "ReplyDLQ",
        "ReplyQueue",
        "AlertTopic",
        "AlertEmailSubscription",
        "HttpApi",
        "SendCheckinFunction",
        "WebhookFunction",
        "ProcessReplyFunction",
        "SweeperFunction",
        "DailySummaryFunction",
        "DashboardFunction",
        "SthScheduleGroup",
        "SchedulerRole",
        "CheckinSchedule",
        "SummarySchedule",
        "SweeperSchedule",
        "ReplyDLQAlarm",
    }
    assert expected <= set(resources)
    assert len(resources) >= 30


def test_globals_are_python312_arm64_and_use_agent_layer(template, resources):
    globals_fn = template["Globals"]["Function"]
    assert globals_fn["Runtime"] == "python3.12"
    assert globals_fn["Architectures"] == ["arm64"]
    assert globals_fn["Layers"] == [Tagged("Ref", "AgentLayer")]
    layer = resources["AgentLayer"]["Properties"]
    assert "python3.12" in layer["CompatibleRuntimes"]
    assert "arm64" in layer["CompatibleArchitectures"]
    assert layer["ContentUri"] == "layers/agent"
    for logical_id, resource in resources.items():
        if resource["Type"] != "AWS::Serverless::Function":
            continue
        props = resource["Properties"]
        assert "Runtime" not in props or props["Runtime"] == "python3.12", logical_id
        assert "Architectures" not in props or props["Architectures"] == ["arm64"], logical_id
        assert "Layers" not in props or props["Layers"] == [Tagged("Ref", "AgentLayer")], logical_id


def test_every_function_handler_resolves_to_real_python_code(resources):
    handlers = {}
    for logical_id, resource in resources.items():
        if resource["Type"] != "AWS::Serverless::Function":
            continue
        handler = resource["Properties"]["Handler"]
        module_name, function_name = handler.rsplit(".", 1)
        module = importlib.import_module(module_name)
        assert callable(getattr(module, function_name)), handler
        handlers[logical_id] = handler

    assert handlers == {
        "SendCheckinFunction": "src.send_checkin.app.lambda_handler",
        "WebhookFunction": "src.webhook.app.lambda_handler",
        "ProcessReplyFunction": "src.process_reply.app.lambda_handler",
        "SweeperFunction": "src.sweeper.app.lambda_handler",
        "DailySummaryFunction": "src.daily_summary.app.lambda_handler",
        "DashboardFunction": "src.dashboard_api.app.lambda_handler",
    }


def _key_schema(table):
    return (
        {a["AttributeName"] for a in table["AttributeDefinitions"]},
        [(k["AttributeName"], k["KeyType"]) for k in table["KeySchema"]],
    )


def test_dynamodb_tables_match_db_module_keys(resources):
    parents = resources["ParentsTable"]["Properties"]
    contacts = resources["ContactsTable"]["Properties"]
    checkins = resources["CheckinsTable"]["Properties"]
    alerts = resources["AlertsTable"]["Properties"]
    updates = resources["UpdatesTable"]["Properties"]

    assert _key_schema(parents) == ({"parent_id"}, [("parent_id", "HASH")])
    assert _key_schema(contacts) == (
        {"family_id", "contact_id"},
        [("family_id", "HASH"), ("contact_id", "RANGE")],
    )
    assert _key_schema(checkins) == (
        {"parent_id", "date"},
        [("parent_id", "HASH"), ("date", "RANGE")],
    )
    assert _key_schema(alerts) == (
        {"family_id", "sk"},
        [("family_id", "HASH"), ("sk", "RANGE")],
    )
    assert _key_schema(updates) == ({"update_id"}, [("update_id", "HASH")])

    for table in (parents, contacts, checkins, alerts, updates):
        assert table["BillingMode"] == "PAY_PER_REQUEST"

    assert checkins["TimeToLiveSpecification"] == {"AttributeName": "ttl", "Enabled": True}
    assert updates["TimeToLiveSpecification"] == {"AttributeName": "ttl", "Enabled": True}


def test_reply_queue_has_150s_visibility_and_one_retry_dlq(resources):
    queue = resources["ReplyQueue"]["Properties"]
    assert queue["VisibilityTimeout"] == 150
    redrive = queue["RedrivePolicy"]
    assert redrive["maxReceiveCount"] == 1
    assert redrive["deadLetterTargetArn"] == Tagged("GetAtt", "ReplyDLQ.Arn")
    dlq = resources["ReplyDLQ"]["Properties"]
    assert dlq["MessageRetentionPeriod"] == 1209600


def test_audio_bucket_is_private_and_keeps_audio_only_one_day(resources):
    bucket = resources["AudioBucket"]["Properties"]
    assert bucket["PublicAccessBlockConfiguration"] == {
        "BlockPublicAcls": True,
        "BlockPublicPolicy": True,
        "IgnorePublicAcls": True,
        "RestrictPublicBuckets": True,
    }
    rules = bucket["LifecycleConfiguration"]["Rules"]
    assert len(rules) == 2
    for rule in rules:
        assert rule["Status"] == "Enabled"
        assert rule["ExpirationInDays"] == 1
    assert {rule["Prefix"] for rule in rules} == {"audio/", "transcripts/"}
    encryption = bucket["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert encryption["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"


def _events(function):
    return function["Properties"].get("Events", {})


def test_webhook_route_is_post_telegram_on_same_http_api(resources):
    events = _events(resources["WebhookFunction"])
    assert set(events) == {"TelegramWebhook"}
    event = events["TelegramWebhook"]
    assert event["Type"] == "HttpApi"
    props = event["Properties"]
    assert props["ApiId"] == Tagged("Ref", "HttpApi")
    assert props["Path"] == "/telegram"
    assert props["Method"] == "POST"


def test_dashboard_routes_are_get_and_options_on_default_stage(resources):
    http_api = resources["HttpApi"]["Properties"]
    assert http_api["StageName"] == "$default"
    events = _events(resources["DashboardFunction"])
    routes = {
        (event["Properties"]["Path"], event["Properties"]["Method"])
        for event in events.values()
    }
    assert routes == {("/dashboard", "GET"), ("/dashboard", "OPTIONS")}
    for event in events.values():
        assert event["Type"] == "HttpApi"
        assert event["Properties"]["ApiId"] == Tagged("Ref", "HttpApi")


def test_process_reply_consumes_sqs_with_partial_batch_failures(resources):
    events = _events(resources["ProcessReplyFunction"])
    assert set(events) == {"ReplyQueueEvent"}
    props = events["ReplyQueueEvent"]["Properties"]
    assert events["ReplyQueueEvent"]["Type"] == "SQS"
    assert props["Queue"] == Tagged("GetAtt", "ReplyQueue.Arn")
    assert props["BatchSize"] == 1
    assert props["FunctionResponseTypes"] == ["ReportBatchItemFailures"]


def test_dashboard_function_is_read_only_and_gets_amplify_url_and_token(resources):
    dashboard = resources["DashboardFunction"]["Properties"]
    env = dashboard["Environment"]["Variables"]
    assert env["CORS_ORIGIN"] == Tagged("Ref", "AmplifyOrigin")
    assert env["DASHBOARD_TOKEN"] == Tagged("Ref", "DashboardToken")
    assert env["DEMO_FAMILY_ID"] == "fam1"
    policies = dashboard["Policies"]
    assert all(isinstance(p, dict) and set(p) == {"DynamoDBReadPolicy"} for p in policies)
    assert {p["DynamoDBReadPolicy"]["TableName"].value for p in policies} == {
        "ParentsTable",
        "ContactsTable",
        "CheckinsTable",
        "AlertsTable",
    }


def test_functions_wire_expected_tables_and_env(resources):
    webhook = resources["WebhookFunction"]["Properties"]["Environment"]["Variables"]
    assert webhook["REPLY_QUEUE_URL"] == Tagged("Ref", "ReplyQueue")
    assert webhook["SEND_CHECKIN_FUNCTION"] == Tagged("Ref", "SendCheckinFunction")
    assert webhook["TG_SECRET_PARAM"] == Tagged("Ref", "TelegramSecretParam")

    checkin = resources["SendCheckinFunction"]["Properties"]["Environment"]["Variables"]
    assert checkin["AUDIO_BUCKET"] == Tagged("Ref", "AudioBucket")
    assert checkin["FFMPEG_BIN"] == Tagged("Ref", "FFmpegBin")
    assert checkin["TG_TOKEN_PARAM"] == Tagged("Ref", "TelegramTokenParam")

    reply = resources["ProcessReplyFunction"]["Properties"]["Environment"]["Variables"]
    assert reply["AUDIO_BUCKET"] == Tagged("Ref", "AudioBucket")
    assert reply["MODEL_ID_PARAM"] == Tagged("Ref", "BedrockModelIdParam")
    assert reply["ALERT_TOPIC_ARN"] == Tagged("Ref", "AlertTopic")

    sweeper = resources["SweeperFunction"]["Properties"]["Environment"]["Variables"]
    assert sweeper["DEMO_SPEED"] == Tagged("Ref", "DemoSpeed")
    assert sweeper["ALERT_TOPIC_ARN"] == Tagged("Ref", "AlertTopic")

    summary = resources["DailySummaryFunction"]["Properties"]["Environment"]["Variables"]
    assert summary["ALERT_TOPIC_ARN"] == Tagged("Ref", "AlertTopic")
    assert summary["MODEL_ID_PARAM"] == Tagged("Ref", "BedrockModelIdParam")


def test_iam_policies_allow_only_needed_services(resources):
    def statements(logical_id):
        out = []
        for policy in resources[logical_id]["Properties"]["Policies"]:
            if "Statement" in policy:
                out.extend(policy["Statement"])
        return out

    def actions(logical_id):
        found = set()
        for statement in statements(logical_id):
            action = statement["Action"]
            found.update(action if isinstance(action, list) else [action])
        return found

    def managed(logical_id):
        found = {}
        for policy in resources[logical_id]["Properties"]["Policies"]:
            if isinstance(policy, dict) and len(policy) == 1 and "Statement" not in policy:
                name, config = next(iter(policy.items()))
                found[name] = config
        return found

    assert actions("WebhookFunction") >= {"sqs:SendMessage", "lambda:InvokeFunction", "ssm:GetParameter"}
    reply_managed = managed("ProcessReplyFunction")
    assert "S3CrudPolicy" in reply_managed
    assert reply_managed["S3CrudPolicy"]["BucketName"] == Tagged("Ref", "AudioBucket")
    assert actions("ProcessReplyFunction") >= {
        "transcribe:StartTranscriptionJob",
        "transcribe:GetTranscriptionJob",
        "transcribe:DeleteTranscriptionJob",
        "bedrock:InvokeModel",
        "sns:Publish",
    }
    checkin_managed = managed("SendCheckinFunction")
    assert checkin_managed["S3CrudPolicy"]["BucketName"] == Tagged("Ref", "AudioBucket")
    assert actions("SendCheckinFunction") >= {"polly:SynthesizeSpeech", "ssm:GetParameter"}
    assert "bedrock:InvokeModel" in actions("DailySummaryFunction")
    assert "sns:Publish" in actions("SweeperFunction")
    # Webhook must not get broad S3/polly/bedrock grants.
    webhook_actions = actions("WebhookFunction")
    assert not any(a.startswith(("s3:", "polly:", "bedrock:")) for a in webhook_actions)
    assert not any(
        key.startswith(("S3", "Polly", "Bedrock"))
        for key in managed("WebhookFunction")
    )
    # SageMaker/medical or unused services must not appear
    all_actions = set()
    for logical_id, resource in resources.items():
        if resource["Type"] == "AWS::Serverless::Function":
            all_actions |= actions(logical_id)
    assert not any(a.startswith("sagemaker:") for a in all_actions)


def test_scheduler_has_per_parent_0730_ist_schedule_including_sunday(resources, template):
    params = template["Parameters"]
    assert params["CheckinCron"]["Default"] == "cron(30 7 * * ? *)"
    assert "Sunday" in params["CheckinCron"]["Description"]
    assert params["DefaultParentId"]["Default"] == "papa"

    schedule = resources["CheckinSchedule"]["Properties"]
    assert schedule["ScheduleExpression"] == Tagged("Ref", "CheckinCron")
    assert schedule["ScheduleExpressionTimezone"] == "Asia/Kolkata"
    assert schedule["FlexibleTimeWindow"] == {"Mode": "OFF"}
    assert schedule["GroupName"] == Tagged("Ref", "SthScheduleGroup")
    target = schedule["Target"]
    assert target["Arn"] == Tagged("GetAtt", "SendCheckinFunction.Arn")
    assert target["RoleArn"] == Tagged("GetAtt", "SchedulerRole.Arn")
    assert target["Input"].tag == "Sub"
    assert "parent_id" in target["Input"].value and "${DefaultParentId}" in target["Input"].value

    # cron(30 7 * * ? *) has no day-of-week restriction, so Sunday 07:30 fires too.
    expression = params["CheckinCron"]["Default"][len("cron(") : -1].split()
    assert expression == ["30", "7", "*", "*", "?", "*"]


def test_summary_and_sweeper_schedules_and_demo_condition(resources, template):
    summary = resources["SummarySchedule"]["Properties"]
    assert summary["ScheduleExpression"] == "cron(0 20 * * ? *)"
    assert summary["ScheduleExpressionTimezone"] == "Asia/Kolkata"
    assert summary["Target"]["Arn"] == Tagged("GetAtt", "DailySummaryFunction.Arn")

    sweeper = resources["SweeperSchedule"]["Properties"]
    assert sweeper["ScheduleExpressionTimezone"] == "Asia/Kolkata"
    expr = sweeper["ScheduleExpression"]
    assert expr.tag == "If"
    assert expr.value[0] == "DemoFast"
    assert expr.value[1] == "rate(1 minute)"
    assert expr.value[2] == "rate(30 minutes)"
    assert sweeper["Target"]["Arn"] == Tagged("GetAtt", "SweeperFunction.Arn")

    assert template["Parameters"]["DemoSpeed"]["AllowedValues"] == ["1", "60"]
    assert template["Conditions"]["DemoFast"] == Tagged(
        "Equals", [Tagged("Ref", "DemoSpeed"), "60"]
    )

    role = resources["SchedulerRole"]["Properties"]
    assert role["AssumeRolePolicyDocument"]["Statement"][0]["Principal"]["Service"] == [
        "scheduler.amazonaws.com"
    ]
    assert resources["SthScheduleGroup"]["Properties"]["Name"] == "sth"


def test_cloudwatch_alarms_on_dlq_and_lambda_errors(resources):
    dlq_alarm = resources["ReplyDLQAlarm"]["Properties"]
    assert dlq_alarm["Namespace"] == "AWS/SQS"
    assert dlq_alarm["MetricName"] == "ApproximateNumberOfMessagesVisible"
    assert dlq_alarm["Dimensions"] == [
        {"Name": "QueueName", "Value": Tagged("GetAtt", "ReplyDLQ.QueueName")}
    ]
    assert dlq_alarm["Threshold"] == 1
    assert dlq_alarm["ComparisonOperator"] == "GreaterThanOrEqualToThreshold"

    lambda_alarm_ids = [
        "WebhookErrorsAlarm",
        "ProcessReplyErrorsAlarm",
        "SendCheckinErrorsAlarm",
        "SweeperErrorsAlarm",
        "DailySummaryErrorsAlarm",
        "DashboardErrorsAlarm",
    ]
    for alarm_id in lambda_alarm_ids:
        alarm = resources[alarm_id]["Properties"]
        assert alarm["Namespace"] == "AWS/Lambda"
        assert alarm["MetricName"] == "Errors"
        assert alarm["Threshold"] == 1
        assert alarm["AlarmActions"] == [Tagged("Ref", "AlertTopic")]
        dimension = alarm["Dimensions"][0]
        assert dimension["Name"] == "FunctionName"
        assert dimension["Value"].tag == "Ref"


def test_outputs_cover_urls_arns_and_identifiers(template):
    outputs = template["Outputs"]
    for key in (
        "ApiUrl",
        "WebhookUrl",
        "DashboardEndpoint",
        "SendCheckinFunctionArn",
        "SchedulerRoleArn",
        "ScheduleGroupName",
        "ReplyQueueUrl",
        "AudioBucketName",
        "AlertTopicArn",
        "AgentLayerArn",
    ):
        assert key in outputs
        assert outputs[key]["Value"] is not None

    assert "https://${HttpApi}.execute-api.${AWS::Region}.amazonaws.com" == outputs["ApiUrl"]["Value"].value
    assert outputs["WebhookUrl"]["Value"].value.endswith("/telegram")
    assert outputs["DashboardEndpoint"]["Value"].value.endswith("/dashboard")
    assert outputs["SendCheckinFunctionArn"]["Value"] == Tagged("GetAtt", "SendCheckinFunction.Arn")
    assert outputs["SchedulerRoleArn"]["Value"] == Tagged("GetAtt", "SchedulerRole.Arn")


def test_samconfig_is_checked_in_and_targets_the_stack():
    config = tomllib.loads(SAMCONFIG_PATH.read_text())
    deploy = config["default"]["deploy"]["parameters"]
    assert deploy["stack_name"] == "sab-theek-hai"
    assert deploy["region"] == "ap-south-1"
    assert "CAPABILITY_IAM" in deploy["capabilities"]
    assert "DemoSpeed=60" in deploy["parameter_overrides"]
    assert "AmplifyOrigin=*" in deploy["parameter_overrides"]
    gitignore = (ROOT / ".gitignore").read_text().splitlines()
    assert "samconfig.toml" not in gitignore


def test_no_secrets_or_bot_tokens_in_committed_template():
    raw = TEMPLATE_PATH.read_text()
    assert not re.search(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b", raw)
    assert "AKIA" not in raw
    assert "ghp_" not in raw
    assert "github_pat_" not in raw
    template = yaml.load(raw, Loader=CfnLoader)
    token_param = template["Parameters"]["DashboardToken"]
    assert token_param["Default"] == ""
    assert token_param["NoEcho"] is True
    assert template["Parameters"]["TelegramTokenParam"]["Default"].startswith("/sth/")
    assert template["Parameters"]["TelegramSecretParam"]["Default"].startswith("/sth/")


def test_layer_requirements_are_exactly_pinned():
    requirements = (ROOT / "layers" / "agent" / "requirements.txt").read_text().splitlines()
    pins = [line.strip() for line in requirements if line.strip() and not line.startswith("#")]
    assert pins
    assert all("==" in pin for pin in pins)
    assert "strands-agents==1.70.0" in pins
    assert "pydantic==2.14.4" in pins
    assert "boto3==1.45.5" in pins


def test_seed_script_builds_per_parent_0730_ist_schedule(monkeypatch):
    seed = importlib.import_module("scripts.seed_parent")
    assert seed.checkin_schedule_expression("07:30") == "cron(30 7 * * ? *)"
    assert seed.checkin_schedule_expression("07:05") == "cron(5 7 * * ? *)"
    assert seed.checkin_schedule_expression("bogus") == "cron(30 7 * * ? *)"
    assert seed.schedule_name("papa") == "sth-checkin-papa"

    parent = {
        "parent_id": "papa",
        "display_name": "Papa",
        "checkin_time": "07:30",
        "tz": "Asia/Kolkata",
    }
    schedule = seed.build_schedule(
        parent,
        "arn:aws:iam::123:role/sth-scheduler",
        "arn:aws:lambda:ap-south-1:123:function:sth-send-checkin",
        "sth",
    )
    assert schedule["Name"] == "sth-checkin-papa"
    assert schedule["GroupName"] == "sth"
    assert schedule["ScheduleExpression"] == "cron(30 7 * * ? *)"
    assert schedule["ScheduleExpressionTimezone"] == "Asia/Kolkata"
    assert schedule["FlexibleTimeWindow"] == {"Mode": "OFF"}
    assert schedule["State"] == "ENABLED"
    assert schedule["Target"]["Arn"] == "arn:aws:lambda:ap-south-1:123:function:sth-send-checkin"
    assert schedule["Target"]["RoleArn"] == "arn:aws:iam::123:role/sth-scheduler"
    assert json.loads(schedule["Target"]["Input"]) == {"parent_id": "papa"}
