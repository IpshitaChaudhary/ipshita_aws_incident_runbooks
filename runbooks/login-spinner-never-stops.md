# Login spinner never stops after a correct OTP

**Type:** incident

## Symptoms
A user enters the one-time code for a phone-number login. The code is accepted, but the screen shows the spinner for as long as the user waits. The report arrived right after an infrastructure migration, so the first suspicion was the new setup.

## Impact
Seen in the development environment: every successful login looked broken on the web app. Wrong codes still behaved correctly, which made the problem look intermittent.

## Diagnosis
Every layer was timed on the same attempt before touching code:

| Layer | Result |
|---|---|
| Five custom-auth Lambda triggers | 0 errors, 0 throttles; verify and define steps 20-60 ms |
| Create-challenge step (sends the SMS) | about 1-1.3 s, normal for an external SMS gateway call |
| OTP delivery queue | 0 visible, 0 in flight, 0 delayed |
| Application's post-login endpoint | HTTP 200 in about 0.8 s, both attempts |
| CDN configuration | identical to the known-good reference distribution |
| Static assets in the bucket | 200 OK (an earlier 403 was my test URL: the origin path prefix is already in the origin configuration) |

Everything after the code was accepted was fast, so the wait was inside the browser. Reading the verify-OTP component showed the loading flag turned **on** before verification and turned **off** only in the failure branch.

## Root cause
A front-end bug, not infrastructure. When post-login handling was moved from the component into a shared service helper (about three months earlier), the line that resets the loading flag on the success path was dropped. `git blame` on the file dated the change before the migration, which closed the "did we break it" question.

## Fix
Recommended fix. When this was written the change had been identified but not yet applied, so treat it as a proposal until it ships. Reset the flag whenever verification finishes, in a `finally` block, not per branch:

```ts
this.loading.set(true);
try {
  const result = await this.auth.verifyOTP(code);
  if (result.isSignedIn) { /* continue to post-login */ } else { /* show the error */ }
} finally {
  this.loading.set(false);
}
```

## Prevention
- Add a component test that asserts the flag is `false` after a successful verification as well as after a failed one.
- Time every layer on one attempt before blaming the most recent change, and use blame/history to date a bug before deciding it is related to a migration.
- Test URLs against the real origin path: a 403 from a wrongly built URL cost an extra investigation step.
