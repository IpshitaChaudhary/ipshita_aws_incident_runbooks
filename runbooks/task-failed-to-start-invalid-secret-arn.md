# TaskFailedToStart: "an invalid ARN format for the Secrets Manager secret was specified"

**Type:** incident

## Symptoms
After registering a new task definition revision, new tasks stopped with `TaskFailedToStart` and a message like: "Trying to retrieve secret with value arn:...:KEY::arn:...:KEY:: resulted in error: an invalid ARN format".

## Impact
The new revision never became healthy, so the rollout could not complete. The previous tasks kept serving, because the service keeps its minimum healthy percent and the circuit breaker rolls back a failing deployment.

## Diagnosis
1. Read the stopped task reason (`aws ecs describe-tasks`, field `stoppedReason`) and the service events. The message prints the offending `valueFrom` verbatim, and here it showed the same ARN twice in a row.
2. Compare the failing revision with the last good one as JSON, looking only at `containerDefinitions[].secrets` and `environment`. Do **not** read secret values to do this: a diff of the task definitions is enough and keeps values out of your terminal.
3. Confirm the expected shape: `arn:aws:secretsmanager:REGION:ACCOUNT:secret:NAME-SUFFIX:JSON_KEY::`. The suffix is the six random characters Secrets Manager appends, and the trailing `::` is required when a JSON key is selected.

## Root cause
A new environment variable was added to the task definition by hand and its `valueFrom` was pasted twice, producing one string with two ARNs glued together.

## Fix
1. Copy the last good revision, change only the broken entry, and register it as a new revision.
2. Point the service at the new revision with `update-service`. Do this only with the owner's explicit go-ahead on production: say which revision, what changes, and how to roll back (the previous revision number) before running it.
3. Watch the deployment until running equals desired and the stopped-task count stays at zero.

## Prevention
- Validate every `valueFrom` in CI before registering a revision. The cheapest check catches this exact bug: fail when the value contains `arn:` more than once. For the form used here (one JSON key from the default secret version) a full pattern is `^arn:aws:secretsmanager:[a-z0-9-]+:\d{12}:secret:[A-Za-z0-9/_+=.@-]+-[A-Za-z0-9]{6}:[^:]+::$`. Other valid forms exist (no key, a version stage or version id, SSM parameters), so widen the pattern to whatever your services really use.
- The standard pipeline deploy action copies the service's **current** task definition and swaps only the image. A hand-edited revision that the service is not moved to is silently lost on the next deploy, so keep the source of truth in code.
- Register, then run a tiny task in a non-production service before touching production.
