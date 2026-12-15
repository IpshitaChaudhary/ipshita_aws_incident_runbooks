# Queue retry storm after a partner API starts rejecting messages

**Type:** incident

## Symptoms
- Production 5xx alarm fired on the load balancer, with roughly a thousand 502/504 responses in about twenty minutes.
- Host CPU on the application servers pinned at 100%.
- The queue's "messages sent per 30 minutes" graph went from about 100 to more than 90,000 in under three hours.

## Impact
Customer-facing errors for about twenty minutes. Orders were also not reaching the partner system. A second environment with the same bug ran unnoticed for days and produced a cloud bill of several thousand dollars (see Root cause).

## Diagnosis
1. Look at the queue first: `ApproximateNumberOfMessagesVisible`, `NumberOfMessagesSent` and the age of the oldest message. Sent growing much faster than orders placed means messages are being re-queued by our own code.
2. Find the consumer. Here an event source mapping fed a Lambda function (batch size 10), and the Lambda called back into the application.
3. Read the consumer's errors: nearly every invocation failed with the same partner validation error, which is a 400 and will never succeed on retry.
4. Read the application code path for failures: it pushed the failed message straight back onto the same queue with no delay and no attempt counter.
5. Check whether a dead-letter queue is attached. One existed but was not wired to the source queue, and the other environment had none.

## Root cause
The partner started rejecting every new order with a validation error about a field we had always sent but never needed. Nothing changed on our side. A permanent (4xx) failure was handled like a temporary one: the application re-queued it immediately, the consumer picked it up immediately, and the loop multiplied with every new order. Each loop iteration also hit the application, which starved real traffic of CPU.

In the second environment each Lambda invocation also fetched a fresh machine-to-machine token from the identity provider before calling the application, so every retry was billed as a token request.

## Fix
1. **Stop the loop without losing data.** Save the event source mapping configuration to a file, then disable the mapping. Messages stay in the queue (retention is days), so nothing is lost.
2. Ship the code change that stops sending the field the partner now rejects. Routing permanent errors to a dead-letter queue and backing off on re-queue were identified as follow-ups (see Prevention), they were not part of the hotfix.
3. **Re-enable carefully.** Turn the mapping on with a maximum concurrency of 2 and a batching window of about 30 seconds so a backlog cannot burst against the application, watch for a few cycles, then restore the original configuration from the saved file.
4. For the other environment, purge the backlog (it only held copies of one test order), then re-enable with the same concurrency cap.

## Prevention
- Attach a dead-letter queue to every source queue with `maxReceiveCount` of about 5, and alarm on "DLQ not empty".
- Re-queue with a delay and an attempt counter (exponential backoff), and never re-queue a 4xx.
- Cache the machine-to-machine token inside the Lambda execution environment until shortly before it expires.
- Keep a cost-spike alarm that compares the last few hours with the previous days, so a runaway loop pages a human within hours instead of showing up on the monthly bill.
- Ask the partner for change notices, and keep a copy of their error codes in the consumer so permanent errors are recognised on sight.
