# Self-hosted log and APM server stopped storing data (Elasticsearch out of memory)

**Type:** incident

## Symptoms
- Dashboards showed nothing newer than a month ago.
- The APM intake endpoint answered about 95% 5xx (around 4 million requests a day), and its log said "queue is full".
- The load balancer in front still showed healthy targets.

## Impact
About a month without application traces or browser monitoring data. Logs shipped by the file agents were also not searchable.

## Diagnosis
1. Check the data node first, not the intake: `systemctl status elasticsearch`, then the end of its log. It had died with `OutOfMemoryError` right after a reboot and was never started again. The heap was 2 GB on a 3.8 GB host.
2. Check the load balancer health check. It called a Kibana endpoint, which does not test Elasticsearch, so the targets stayed "healthy".
3. Break the intake traffic down by path: about 97% was browser real-user-monitoring events and only about 3% came from backend services.
4. Check disk: two old file-shipper indices (about 60 GB) from before a migration were still on the disk and no cleanup ran.

## Root cause
A single-node Elasticsearch ran out of heap after a reboot and stayed down. The intake server buffered events in memory until its queue filled, then rejected everything. Nothing watched Elasticsearch itself, and the only health check tested a different component.

## Fix
No resize and no extra cost were allowed, so the fix removed load instead of adding hardware:
1. Take a disk snapshot and copy the configuration files before touching anything.
2. Start Elasticsearch with the intake server paused, wait for the cluster to answer.
3. Set replicas to 0 (a single node can never place replicas, so every index was yellow) and set it in the index template too.
4. Add a cleanup script run by cron every three days: roll over the write aliases and delete data indices older than three days. It must never match system indices (`.kibana`, `.reporting`). The first run freed about 60 GB.
5. Start the intake server, then confirm events are being stored and the heap stays between 20% and 50%.
6. Restart Kibana: its plugins stayed red after the data node came back.

## Prevention
- Publish the JVM heap percentage to CloudWatch every five minutes and alarm above 75% for three periods, with missing data treated as breaching so "Elasticsearch is down" also alarms.
- Make the load balancer health check query Elasticsearch (`_cluster/health`), not Kibana.
- Sample browser monitoring (a rate of about 5% is plenty) so one noisy client cannot dominate the intake.
- Plan the upgrade off an end-of-life major version, or move to a managed service.
