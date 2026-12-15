# ECS deploy stuck: container agents loop on "waiting for instance to go InService"

**Type:** incident

## Symptoms
- A rolling deploy sat at the same task count for more than twenty minutes.
- `aws ecs list-container-instances` showed several instances with `agentConnected: false`, although the Auto Scaling group reported them `InService`.
- The agent log repeated "Waiting for instance to go InService", then logged a critical error and restarted.

## Impact
Backend deploy delayed by about twenty minutes during a hotfix. Running tasks kept serving, because only the agent was restarting, not the containers.

## Diagnosis
1. Compare connected and disconnected instances: `agentConnected` per container instance, and the age of each agent process.
2. On a disconnected instance read the agent log and `/etc/ecs/ecs.config`. The launch template set `ECS_WARM_POOLS_CHECK=true`, which makes the agent wait until the instance metadata says the instance is `InService`.
3. Ask the metadata service directly (IMDSv2, token first): `curl -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/autoscaling/target-lifecycle-state`.
4. The call returned **404** on every server, including healthy ones. Agents that had started before the change kept working, which is why only some servers were affected.

## Root cause
The flag assumes the metadata path exists. Later testing showed that the path returns 404 on instances launched into a group that has no warm pool, and returns `InService` (or `Warmed:Running` for pooled instances) once a pool exists. The flag was on, the pool was not, and any agent restart turned that into a crash loop. Why the agents restarted when they did was never found.

## Fix
1. Back up `/etc/ecs/ecs.config` on each affected instance.
2. Set `ECS_WARM_POOLS_CHECK=false` and run `systemctl restart ecs`. This restarts the agent only, the containers keep running.
3. Wait for `agentConnected: true` on all instances. The stalled rollout resumed by itself.
4. Make it permanent in a new launch template version with the flag set to `false` (the group launches from `$Latest`), after the deploy has finished. Do not roll the instances in the middle of a hotfix.

## Prevention
- Turn the flag on only together with a warm pool, and test the exact metadata path on one instance first.
- When a warm pool is wanted again, use a **running-state** pool with **no launch lifecycle hook** (a running instance never reboots, so the hook would wait and then abandon). Add a small systemd unit that flips the flag to `false` once the metadata says `InService`, so a later agent restart never depends on the metadata path.
- Alarm on "connected container instances is lower than group size" so this shows up before a deploy does.
