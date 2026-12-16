# Provider adapters and generation jobs

## Current scope

The repository now includes a local job planner. It validates a generation request against a provider capability registry and produces a machine-readable execution plan. It does **not** call an API, inspect environment variables, generate media, upload files or spend credits.

A job marked `ready_for_adapter_review` is not a completed integration and is not permission to execute. It means only that the request passed the planner's static checks.

## Inputs

- `examples/provider-registry.json`: illustrative provider declarations. Providers are disabled by default.
- `examples/generation-request.json`: example request. Its cost is unknown and approval is false, so the plan is blocked.

Run:

```bash
python scripts/provider_jobs.py examples/generation-request.json --registry examples/provider-registry.json --output projects/demo/job-plan.json
```

Exit codes: 0 = plan created without blocking reasons; 3 = plan created but blocked; 2 = invalid input or file error.

## Request fields

| Field | Meaning |
|---|---|
| job_id | Stable, unique job identifier |
| shot_id | Existing storyboard shot identifier |
| provider | Exact provider name in the registry |
| capability | Required operation |
| prompt | Approved prompt text |
| estimated_cost | Numeric estimate, or null when unknown |
| approved_budget | Maximum budget authorized for this job |
| human_approved | Explicit approval of the described operation |

The planner checks provider enablement, declared capability, approval, budget and presence of a credential-variable *name*. It never reads the variable or its secret value. A known cost estimate is required before a job can pass the static gate.

## Implementing a real adapter

A real adapter must be a separate, reviewed implementation. It must:
1. Validate provider-specific input constraints before submission.
2. Read credentials from environment variables or a secret manager at runtime.
3. Show the exact provider, model, prompt, inputs, estimated charge and output destination before requesting approval.
4. Require approval for that exact job; approval for one shot/provider does not authorize another.
5. Handle asynchronous job IDs, status polling, cancellation, timeouts and provider errors.
6. Preserve the original request and all attempt metadata.
7. Download output safely and validate media type, size, dimensions, duration and integrity.
8. Produce an asset provenance record and leave the asset pending human review.
9. Avoid automatic retries that can incur duplicate charges.
10. Never log credentials or private source media.

Do not execute live adapters until the provider, model, API access, pricing, data handling, licence terms and user's authorization have been verified. Optional provider-specific execution adapters and a separate YouTube OAuth workflow are now described in ADVANCED_PRODUCTION.md. The planner itself remains dry-run only.
