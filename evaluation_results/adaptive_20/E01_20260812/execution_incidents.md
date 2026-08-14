# E01 execution and post-processing incidents

| Stage | Incident | Effect on evidence | Resolution |
|---|---|---|---|
| Initial V2det attempt | 256-token generation limit truncated an unclosed `<think>` block, contaminating the would-be doctor text | Run stopped; no result file was produced; excluded as invalid | Increased V2det output limit to 1024 and passed a one-case integration check |
| First formal interactive attempt | Parent interactive session ended before completion | No result file; excluded as aborted | Moved execution to persistent user unit `lingxi-e01.service` with an EXIT/INT/TERM model-shutdown trap |
| Qualitative audit build | `case_metrics.csv` booleans (`True`/`False`) were parsed as floats | Builder raised `ValueError`; no audit packet was created and raw artifacts were unchanged | Parsed booleans explicitly; regenerated 15-case unique audit packet; script compiles |
| First final-manifest refresh | E02 had already started on GPU0 while the E01 manifest was refreshed | The temporary `hardware_after_shutdown` field showed E02 GPU0 usage and was not valid E01 shutdown evidence | Final manifest must be regenerated after E02 stops; the replacement timestamp and GPU0=idle snapshot supersede the temporary refresh |

No failed or aborted attempt was selected as a result. The valid E01 dialogue and diagnosis files remain unchanged; only derived analyses and manifests were regenerated.
