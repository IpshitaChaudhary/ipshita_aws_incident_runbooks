# ipshita_aws_incident_runbooks

Runbooks written after real production incidents and changes on an AWS stack (ECS on EC2, ALB, CloudFront, SQS, Lambda, Cognito, self-hosted Elastic). Each one is organised the way you need it at 3 a.m.: what you see, what to check in what order, what fixed it, and what stops it coming back.

Everything is **sanitized**: no company or vendor names, account IDs, ARNs, hostnames, IP addresses or e-mail addresses. A small checker enforces that on every push.

## Index

| Runbook | Type | In one line |
|---|---|---|
| [Queue retry storm](runbooks/queue-retry-storm.md) | incident | A partner rejects every message, our code re-queues it instantly, and the loop takes the site down and runs up the bill |
| [ECS agents stuck on "waiting for InService"](runbooks/ecs-agent-stuck-waiting-for-inservice.md) | incident | A warm-pool flag without a warm pool crash-loops the agent and stalls a deploy |
| [TaskFailedToStart: invalid secret ARN](runbooks/task-failed-to-start-invalid-secret-arn.md) | incident | A pasted-twice `valueFrom` stops a new task definition revision |
| [Login spinner never stops after a correct OTP](runbooks/login-spinner-never-stops.md) | incident | Every infrastructure layer was fast; the bug was a missing flag reset in the front end |
| [Log server out of memory](runbooks/log-server-elasticsearch-oom.md) | incident | Elasticsearch died after a reboot and nothing noticed for a month |
| [EC2 to ECS cutover checklist](runbooks/ec2-to-ecs-cutover-checklist.md) | checklist | Moving web and API behind the same load balancer with a one-edit rollback |

## Format

Two types, each with required `##` sections that the checker verifies:

- **incident**: Symptoms, Impact, Diagnosis, Root cause, Fix, Prevention.
- **checklist**: Before, Cutover, Rollback, After.

Start from [`templates/incident.md`](templates/incident.md) or [`templates/checklist.md`](templates/checklist.md). A runbook states what is proven and what is only likely, and every fix includes the backup taken first and how to undo it.

## The checker

```bash
pip install -r requirements-dev.txt
python tools/check_runbooks.py     # structure + privacy scan + README index
pytest -q                          # tests for the checker and for every runbook here
```

[`tools/check_runbooks.py`](tools/check_runbooks.py) fails when a runbook:

- has no `**Type:**` line, or lacks one of its required sections;
- contains a 12-digit number, a real ARN, an e-mail address, an IPv4 address (the instance metadata address is allowed), an AWS access key id or a private key block;
- links to a host that is not on a short allow-list;
- is not linked from this README.

Use placeholders such as `ACCOUNT` and `REGION` in ARNs. The checker catches structure and obvious identifiers, not names: read the text once for company, product and person names before you push.

## CI

[`ci.yml`](.github/workflows/ci.yml) calls the Python and workflow-lint workflows from [ipshita_github_actions_reusable_workflows](https://github.com/IpshitaChaudhary/ipshita_github_actions_reusable_workflows) (pinned to `@v1`) and runs the runbook checker in its own job.
