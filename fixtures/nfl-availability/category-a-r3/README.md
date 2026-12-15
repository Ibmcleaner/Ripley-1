# Category A expected answers R3

R3 uses the controlled inputs and expected answers in the unchanged [R2 fixture directory](../category-a-r2). Its only addition is `rule_id`. The base manifest SHA-256 is `ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da`.

[The R3 overlay](rule-identifiers.json) gives the expected `rule_id` for each existing entry in the corresponding ordered `expected_governing`, `expected_flags`, and `expected_excluded_evidence` arrays. Case N03 applies the overlay to its three named subcases. An empty array adds no IDs. The frozen comparator checks the complete original behavior separately, and the rule bundle tests compare these IDs to the independently re-derived IDs and to the attributed Stage A result.

| Case | IDs added to governing / flags / exclusions |
| --- | --- |
| F01 | R-08, R-08, R-08 / — / — |
| F02 | R-08 / — / — |
| F03 | R-08, R-08 / — / — |
| F04 | R-08 / — / — |
| F05 | R-08 / — / — |
| F06 | R-11, R-08 / R-11 / — |
| F07 | R-10 / R-10 / — |
| F08 | R-08 / — / — |
| F09 | R-07, R-07 / — / — |
| F10 | R-08 / — / — |
| F11 | — / R-02 / R-02 |
| F12 | R-08 / R-03 / R-03 |
| F13 | — / R-13 / R-03 |
| F14 | — / R-05 / — |
| F15 | R-08, R-08, R-08, R-08 / — / — |
| F16 | R-08 / — / — |
| N01 | R-10 / R-10, R-10 / — |
| N02 | — / R-04 / R-04 |
| N03 | A: — / R-02 / R-02. B: R-07 / — / —. C: — / — / —. |
| N04 | — / R-05 / — |
| N05 | R-08 / — / — |
| N06 | — / R-02 / R-02 |
| N07 | — / R-01 / — |
