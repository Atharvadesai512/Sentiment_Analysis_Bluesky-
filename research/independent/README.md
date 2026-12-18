# Independent three-day collector

This is a scheduled Cloudflare Worker with D1 storage and no public HTTP route. It can operate without GitHub, Codex or a running laptop after the account owner authorizes Wrangler and the deployment succeeds. The initial browser links expired before authorization on December 18. A local build or test does not prove a deployment.

## Start and verify

Use the original computer and a Cloudflare Free account. Open [Cloudflare](https://dash.cloudflare.com/login) and complete login or free signup before opening a short-lived Wrangler consent page. No token or password needs to be sent in chat. Run the following in PowerShell 7 from the project root if starting manually.

~~~powershell
.\research\independent\manage.ps1 start
~~~

If the laptop browser keeps repeating verification, use [Wrangler device login](https://developers.cloudflare.com/changelog/post/2026-08-04-wrangler-login-device-flow/) instead. Sign in to the Cloudflare dashboard in your phone browser first. Then run the command below in a private terminal on the laptop. Open https://dash.cloudflare.com/oauth2/device on the phone and enter the temporary code shown on the laptop. Only approve your own request. Keep the code private and leave the terminal open through deployment. You can also use the device page in the browser where you already signed in on your laptop.

~~~powershell
.\research\independent\manage.ps1 start -Device
~~~

Review Wrangler's requested permissions for account and user lookup, Workers scripts, and D1. Credentials use the Windows keychain. The start command signs in and then deploys if authorization succeeds. If already authorized, use the deploy stage instead. The script creates a dedicated D1 database and Worker named sentiment-72h-107eae7e. It does not activate paid services. Use only the intended account. If the CLI reports an error, verify the deployment before relying on the schedule.

Cloudflare documents [up to 15 minutes for trigger changes](https://developers.cloudflare.com/workers/configuration/cron-triggers/). After propagation, check the scheduled events in Workers & Pages and confirm that the count or latest UTC time advances at two different checks while there are gaps.

~~~powershell
.\research\independent\manage.ps1 status
~~~

On the phone, open Cloudflare's dashboard, select D1 and open the dedicated database's Console. Use the following aggregate query. Counts include partial and empty responses.

~~~sql
SELECT COUNT(*) AS saved, SUM(post_count) AS returned,
       SUM(backfilled) AS delayed, SUM(partial) AS partial,
       MAX(fetched) AS latest_utc,
       (SELECT COUNT(*) FROM retries) AS pending_retries
FROM snapshots;
~~~

## Timing, uncertainty and limits

The time guard permits samples for December 18–20, 2026 UTC only. Each two-minute pass handles one missing topic-hour, prioritizing the current hour and then the oldest gaps. A full day schedules at most 720 passes for 144 new topic-hours. The last six slots become eligible at 23:05 UTC on December 20. Recovery ends at noon UTC on December 21. After this time the guard makes future calendar triggers inert. Scheduling, CPU limits, network failures and search availability can still affect completion. A delayed response can differ from one obtained live. Retain backfill flags.

The [Workers Free allowance](https://developers.cloudflare.com/workers/platform/pricing/) and [D1 Free allowance](https://developers.cloudflare.com/d1/platform/pricing/) are shared across the account. Each pass reads at most 432 snapshot indexes plus retry records. CPU time includes encryption. A runtime limit error may require adjustment. Check the actual counts before drawing any conclusions.

## Private recovery

D1 stores encrypted snapshots and failure details alongside coverage metadata. The private decryption key remains in ignored storage on the original laptop. Do not lose it. Keep raw content out of Git. Existing GitHub collectors may run in parallel as backup. Each service operates independently. Never sum the services' counts.

After the observation window, check for 432 topic-hours or wait for the end of the retry period. Export when the count is stable. The export command writes numbered encrypted ZIP files with at most 200 records each.

~~~powershell
.\research\independent\manage.ps1 export
~~~

Use the existing Python study environment. Pass the complete set of exported ZIP files to python -m research.cloud.restore in a single call. If including the verified GitHub archive, pass it in the same call before any prior imports so earliest successful responses win. Existing local snapshots always remain immutable. Review coverage, document missing requests and report Checkpoint D before scoring. Apply the [governance rules](../paper/data_governance.md) and review D1 retention after recovery. Database rows do not expire automatically.

## Offline tests

~~~powershell
node research/independent/test.mjs
.\research\independent\manage.ps1 check
node research/independent/test_runtime.mjs
python -m unittest research.independent.test_import
~~~

These tests use generated keys and artificial responses. They verify the late-start simulation, calendar, retry handling, local runtime, D1 write behavior and compatibility with the existing decryption format.
