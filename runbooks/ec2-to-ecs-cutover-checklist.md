# Moving a production web app and API from EC2 to ECS behind the same load balancer

**Type:** checklist

The design reuses the existing load balancer and CDN distribution. Only the target group behind the API host rule changes, so there is nothing to repoint in DNS and rollback is one listener-rule edit.

## Before
- [ ] New ECS services exist with **0 desired tasks** and the new target groups are empty. Nothing public points at them yet.
- [ ] Infrastructure code: the cutover listener rules are declared but **not applied**. A plain `terraform apply` would create them and raise the services from 0 to N tasks, which sends live traffic to a target group that has nothing in it. Use `-target` for everything else until the cutover step.
- [ ] Secret parity: every key in the old environment file exists in the new secret (count both, for example 183 of 183) and every secret reference in the task definition resolves. Write secrets with JSON that keeps non-ASCII characters intact: the AWS CLI `file://` path on Windows re-encoded a currency symbol once.
- [ ] Smoke-test the new stack through a local proxy or a test host header, and compare API responses byte for byte against the old stack for the same requests.
- [ ] QA covers the risky flows: login with OTP, cart, coupon, checkout up to payment, one small real payment right after cutover, the mobile apps, and SEO endpoints.
- [ ] The rollback steps below were run once on a copy or read through by a second person.
- [ ] Naming: the Auto Scaling group tag overrides the launch template tag, so set the instance `Name` on the group with propagate-at-launch, not only in the template.
- [ ] Alarms are listed: which ones point at the old servers and must be repointed, and which new ones are needed.

## Cutover
- [ ] Announce the window and pick a low-traffic hour.
- [ ] Scale the ECS services up and wait until every task is healthy in its target group.
- [ ] Apply the listener rule that sends the API host to the new target group (and the web path to the new web target group).
- [ ] Immediately repeat the smoke test and the one small real payment against production.
- [ ] Watch load balancer 5xx, target response time and healthy host count for the first 30 minutes.

## Rollback
- [ ] Edit the listener rule back to the old target group. The old servers stay running and untouched during the whole soak period, so this is instant.
- [ ] Scale the new services back to 0 only after traffic is confirmed on the old servers.
- [ ] Write down what failed before trying again.

## After
- [ ] Repoint the CPU alarm from the old server group to the new one, and add the new alarms: no healthy targets for the web service for 2 minutes, and a CDN 5xx rate (the first cutover had JavaScript errors that no alarm saw).
- [ ] Confirm logs for both services land in the log group with a retention period, and deploy notifications reach the team channel.
- [ ] Wait about five days with the old servers idle, then delete the old resources in a written order (servers, group, target groups, rules, alarms) and tell the team first.
- [ ] Update the infrastructure code so the next plan shows no drift.
