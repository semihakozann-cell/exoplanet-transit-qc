# PhenoBlast research records

This project defines a local [JSON Schema 2020-12](https://json-schema.org/draft/2020-12) profile for documenting a hypothesis and one version of its analysis. The [schema](../phenoblast/record.schema.json) works offline. It is independent of the hosted service and its API.

~~~sh
python -m phenoblast.example > ../synthetic-record.json
python -m phenoblast.validate ../synthetic-record.json --root .
~~~

The [worked example](../phenoblast/example.json) uses eight simulated pairs with a mean difference of 1.5 ms. The uncertainty describes the sample standard deviation of those differences. The fixture is a local example with an unpublished research record. The software itself is versioned separately.

| Field | What to record |
|---|---|
| Identity | A stable record ID, ISO date, project and type of study. Create a new ID for changed analyses. |
| `hypothesis` | Claim, alternative, primary endpoint, decision rule and when the hypothesis was formed. A preregistered study requires a registration reference. |
| `sources` | Provider, approved identifier, version, access date, rights, redistribution status and SHA-256 of the inputs. The example hashes compact UTF-8 JSON for two synthetic arrays. |
| `method` and `conditions` | Software and version, parameters and units, procedure, seed, design, experimental settings, controls, analysis unit, sample size and exclusions. |
| `results` | Endpoint, statistic, estimate, units, uncertainty method, classification and interpretation. Describe missing estimates with `null` and an explicit reason. |
| `quality` | Assign data and inference labels separately. Use `pass`, `marginal`, `inconclusive` or `invalid`, with rationale and limitations. |
| `github` | Set `unpublished` with null location fields for local work. For `released`, supply the HTTPS repository, tag and full commit hash. Verify that the tag resolves to that commit. |
| `reproduction` | Runtime, lock paths and hashes, commands in order, expected outputs and a check. The validator treats commands as text. |
| `disclosure` | Visibility, privacy declaration and review note. Keep sensitive records outside the repository. |

Use proportions for interval levels, such as 0.68 or 0.95. Report scale, statistic and method explicitly. A bare range has a null level. The validator checks the primary endpoint, interval ordering, dates and optional lock hashes. Scientific interpretation and consent require separate review.
