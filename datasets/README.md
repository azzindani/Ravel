# datasets/ — the cards of published datasets

One file per Hugging Face dataset, named as the repository: `<NAME>.md` is the `README.md`
of `Azzindani/<NAME>`. `ravel publish <corpus> -w <workspace> --repo Azzindani/<NAME>`
exports the corpus, puts this card beside it and uploads both; it refuses a dataset with no
card here. A card states what was measured, so it is written and reviewed like code and
never generated at publish time.

**Names**: `<COUNTRY>_<KIND>_<YYMM>`, the month of the snapshot.

| dataset | corpus | status |
|---|---|---|
| `CA_LAWS_2611` | `ca_laws` | published, with embeddings |
| `US_CFR_2611` | `us_cfr` | published, with embeddings |
| `JP_LAWS_2611` | `jp_egov` | published, with embeddings |
| `FR_LAWS_2611` | `fr_legi` | rebuilt to the standard and republished without embeddings (2026-11-29); they follow once embedded |
| `DE_LAWS_2611` | `de_gii` | published, with embeddings |
| `EU_LAWS_2611` | `eu_lex` | published, with embeddings |
| `ES_LAWS_2611` | `es_boe` | published without embeddings (2026-11-29); they follow once embedded |
| `US_FR_2611` | `us_fr` | published, with embeddings (2026-12-02) |
| `NO_LAWS_2612` | `no_lovdata` | published without embeddings (2026-12-04); they follow once embedded |
| `ID_REG_RAG_2611` | `id_reg_markdown` | rebuilt to the standard and republished with embeddings (2026-12-05, revision 4) |

On publishing, add the registry files the dataset was built with to
`registry/published.yaml`: they are frozen from then on (`docs/pipeline/PROFILES.md` §7).
