# Texas relevance audit

These are **17 deterministic test cases** for Software Engineer in Texas, US. The original 50 postings and rejected plan were unavailable. These counts cannot estimate the live acceptance rate. No postings were retrieved during this audit.

Only title and geography were applicable. Seniority, work mode and required skills were unspecified and contributed neither points nor weight. The score divides the sum of weighted title and geography scores by 65, using weights of 40 and 25. Unknown values contribute 50 points before weighting. The acceptance threshold remains 70 and the borderline threshold remains 50. Hard exclusions take precedence. Missing location evidence now prevents acceptance even above 70.

The location column shows the normalized provider display label. The area column shows the separate test hierarchy, which the old normalizer discarded. All cases used the US search market. Each posting was evaluated in isolation with no approved alternatives, so no duplicate counting or ranking is involved.

## After

| Case | Title | Normalized location | Area hierarchy | Title score | Geography | Other scores | Final | Classification | Reason |
|---:|---|---|---|---:|---:|---|---:|---|---|
| 1 | Software Engineer | dallas tx | — | 100 | 100 | N/A | 100 | relevant | Exact title. State TX confirmed by display |
| 2 | Software Engineer | austin | US → Texas → Travis County → Austin | 100 | 100 | N/A | 100 | relevant | Exact title. State TX confirmed by area |
| 3 | Software Engineer | houston texas | — | 100 | 100 | N/A | 100 | relevant | Exact title. State TX confirmed by display |
| 4 | Software Engineer | san diego ca | — | 100 | 0 | N/A | 61.54 | irrelevant | Outside requested state (CA vs TX). Exact title |
| 5 | Mechanical Engineer | dallas texas | — | 50 | 100 | N/A | 69.23 | irrelevant | Unrelated engineering discipline. Software engineering role unconfirmed. Title overlap 50%. State TX confirmed by display |
| 6 | Senior Software Engineer | austin tx | — | 100 | 100 | N/A | 100 | relevant | Software engineering title variant. State TX confirmed by display |
| 7 | Software Engineer | Missing | — | 100 | Unknown | N/A | 80.77 | insufficient information | Exact title. State metadata missing. Unknown location |
| 8 | Software Developer | houston tx | — | 100 | 100 | N/A | 100 | relevant | Software engineering title variant. State TX confirmed by display |
| 9 | Software Development Engineer | plano texas | — | 100 | 100 | N/A | 100 | relevant | Software engineering title variant. State TX confirmed by display |
| 10 | Engineer | dallas texas | — | 50 | 100 | N/A | 69.23 | borderline | Software engineering role unconfirmed. Title overlap 50%. State TX confirmed by display. Score below 70. Title score below 60 |
| 11 | Software Engineer | dallas | — | 100 | 0 | N/A | 61.54 | borderline | Exact title. State TX unconfirmed. Score below 70 |
| 12 | Software Engineer | dallas texas | US → California → Dallas | 100 | 0 | N/A | 61.54 | irrelevant | Conflicting state metadata. Exact title |
| 13 | Software Engineer | dallas tx | Canada → Ontario → Dallas | 100 | 0 | N/A | 61.54 | irrelevant | Non-US location metadata. Exact title |
| 14 | Software Programmer | dallas tx usa | — | 100 | 100 | N/A | 100 | relevant | Software engineering title variant. State TX confirmed by display |
| 15 | Civil Engineer | austin texas | — | 50 | 100 | N/A | 69.23 | irrelevant | Unrelated engineering discipline. Software engineering role unconfirmed. Title overlap 50%. State TX confirmed by display |
| 16 | Backend Software Engineer | round rock tx | — | 100 | 100 | N/A | 100 | relevant | Software engineering title variant. State TX confirmed by display |
| 17 | Software Engineer | texas county oklahoma | — | 100 | 0 | N/A | 61.54 | irrelevant | Outside requested state (OK vs TX). Exact title |

## Before

| Case | Title | Normalized location | Area hierarchy | Title score | Geography | Other scores | Final | Classification | Reason |
|---:|---|---|---|---:|---:|---|---:|---|---|
| 1 | Software Engineer | dallas tx | — | 100 | 0 | N/A | 61.54 | borderline | Exact title. Requested locality unconfirmed · Below 70 · Location score zero |
| 2 | Software Engineer | austin | US → Texas → Travis County → Austin | 100 | 0 | N/A | 61.54 | borderline | Exact title. Requested locality unconfirmed · Below 70 · Location score zero |
| 3 | Software Engineer | houston texas | — | 100 | 100 | N/A | 100 | relevant | Exact title |
| 4 | Software Engineer | san diego ca | — | 100 | 0 | N/A | 61.54 | borderline | Exact title. Requested locality unconfirmed · Below 70 · Location score zero |
| 5 | Mechanical Engineer | dallas texas | — | 50 | 100 | N/A | 69.23 | borderline | Title overlap 50% · Below 70 · Title below 60 |
| 6 | Senior Software Engineer | austin tx | — | 100 | 0 | N/A | 61.54 | borderline | Title overlap 100%. Requested locality unconfirmed · Below 70 · Location score zero |
| 7 | Software Engineer | Missing | — | 100 | Unknown | N/A | 80.77 | relevant | Exact title. Unknown location |
| 8 | Software Developer | houston tx | — | 85 | 0 | N/A | 52.31 | borderline | Title overlap 85%. Requested locality unconfirmed · Below 70 · Location score zero |
| 9 | Software Development Engineer | plano texas | — | 100 | 100 | N/A | 100 | relevant | Title overlap 100% |
| 10 | Engineer | dallas texas | — | 50 | 100 | N/A | 69.23 | borderline | Title overlap 50% · Below 70 · Title below 60 |
| 11 | Software Engineer | dallas | — | 100 | 0 | N/A | 61.54 | borderline | Exact title. Requested locality unconfirmed · Below 70 · Location score zero |
| 12 | Software Engineer | dallas texas | US → California → Dallas | 100 | 100 | N/A | 100 | relevant | Exact title |
| 13 | Software Engineer | dallas tx | Canada → Ontario → Dallas | 100 | 0 | N/A | 61.54 | borderline | Exact title. Requested locality unconfirmed · Below 70 · Location score zero |
| 14 | Software Programmer | dallas tx usa | — | 85 | 0 | N/A | 52.31 | borderline | Title overlap 85%. Requested locality unconfirmed · Below 70 · Location score zero |
| 15 | Civil Engineer | austin texas | — | 50 | 100 | N/A | 69.23 | borderline | Title overlap 50% · Below 70 · Title below 60 |
| 16 | Backend Software Engineer | round rock tx | — | 100 | 0 | N/A | 61.54 | borderline | Title overlap 100%. Requested locality unconfirmed · Below 70 · Location score zero |
| 17 | Software Engineer | texas county oklahoma | — | 100 | 100 | N/A | 100 | relevant | Exact title |
