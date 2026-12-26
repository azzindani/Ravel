# datasets/ — the cards of published datasets

One file per Hugging Face dataset, named as the repository: `<NAME>.md` is the `README.md`
of `Azzindani/<NAME>`. `ravel publish <corpus> -w <workspace> --repo Azzindani/<NAME>`
exports the corpus, puts this card beside it and uploads both; it refuses a dataset with no
card here. A card states what was measured, so it is written and reviewed like code and
never generated at publish time.

**Names**: `<COUNTRY>_<KIND>_<YYMM>`, the month of the snapshot.

**Every card opens with *At a glance***, written for a reader who is not a lawyer or an
engineer: one sentence on what the dataset is, then a table (kind of material, and that it
holds no court decisions unless it does; jurisdiction; language; as of; size; what one row
is, with an example citation that exists in the data; official text or not; licence;
source), *What is not in it*, *What you can use it for* and *Good to know*. *Details*
follows, then the measured sections, a *Use* section with a search and a citation lookup,
and *Other datasets in this family* with every published dataset. Adding a dataset adds a
row to that table in every card.

`ravel publish-card Azzindani/<NAME> …` uploads a card edited after publishing, alone, and
reads it back; the data is not re-exported.

| dataset | corpus | status |
|---|---|---|
| `CA_LAWS_2611` | `ca_laws` | published, with embeddings |
| `US_CFR_2611` | `us_cfr` | published, with embeddings |
| `JP_LAWS_2611` | `jp_egov` | published, with embeddings |
| `FR_LAWS_2611` | `fr_legi` | published, with embeddings (2026-12-05) |
| `FR_AGREEMENTS_2611` | `fr_kali` | published, with embeddings (2026-12-06) |
| `FR_GAZETTE_2611` | `fr_jorf` | published, with embeddings (2026-12-12) |
| `DE_LAWS_2611` | `de_gii` | published, with embeddings |
| `EU_LAWS_2611` | `eu_lex` | published, with embeddings |
| `ES_LAWS_2611` | `es_boe` | published, with embeddings (2026-12-05) |
| `US_FR_2611` | `us_fr` | published, with embeddings (2026-12-02) |
| `NO_LAWS_2612` | `no_lovdata` | published, with embeddings (2026-12-05) |
| `UK_LAWS_2612` | `uk_legislation` | published, with embeddings (2026-12-05) |
| `TW_LAWS_2612` | `tw_law` | published, with embeddings (2026-12-05) |
| `HK_LAWS_2612` | `hk_elegislation` | published, with embeddings (2026-12-05) |
| `AT_LAWS_2612` | `at_ris` | published, with embeddings (2026-12-06) |
| `SE_PARLIAMENT_2612` | `se_riksdagen` | published, text only, no embeddings (2026-12-10, data commit 4c388de) |
| `AT_CASELAW_2612` | `at_judikatur` | published, text only, no embeddings (2026-12-26, data commit a8505bb) |
| `US_TAX_2612` | `us_irm` | published, with embeddings (2026-12-26, data commit c729470) |
| `WTO_AGREEMENTS_2612` | `wto` | published, with embeddings (2026-12-27, data commit 5ae88ba: the first lacked TRIPS Articles 22 to 40) |
| `UK_IMMIGRATION_2612` | `uk_immigration` | published, with embeddings (2026-12-26, data commit 5766759) |
| `UK_TAX_TREATIES_2612` | `uk_tax_treaties` | published, with embeddings (2026-12-26, data commit 6646ff3) |
| `HAGUE_CONVENTIONS_2612` | `hcch` | published, with embeddings (2026-12-26, data commit 11df991) |
| `BASEL_FRAMEWORK_2612` | `basel` | published, with embeddings (2026-12-26, data commit f8ca9f4) |
| `ID_REG_RAG_2611` | `id_reg_markdown` | rebuilt to the standard and republished with embeddings (2026-12-05, revision 4) |
| `FR_CASELAW_2611` | `fr_juri` | published, with embeddings (2026-12-20, data commit 7335a13) |
| `FR_CNIL_2611` | `fr_cnil` | published, with embeddings (2026-12-20, data commit 4e5782e) |
| `FI_LAWS_2612` | `fi_finlex` | published, with embeddings; a partial set, statutes never amended (2026-12-20, data commit 9441362) |
| `FI_STATUTES_2612` | `fi_finlex` | published, with embeddings; every statute in force (2026-12-26, data commit 7e5a5c4) |
| `EU_CASELAW_2612` | `eu_curia` | published, with embeddings (2026-12-20, data commit 248e270) |
| `JP_PARLIAMENT_2612` | `jp_kokkai` | published, with embeddings (2026-12-25, data commit 606ea49) |
| `US_CODE_2612` | `us_code` | published, with embeddings (2026-12-25, data commit 51030c0) |
| `US_CONSTITUTION_2612` | `us_constitution` | published, with embeddings (2026-12-25, data commit 2c5ee5c) |
| `EU_TREATIES_2612` | `eu_treaties` | published, with embeddings (2026-12-25, data commit 370b316) |
| `FR_TAX_2612` | `fr_bofip` | published, with embeddings (2026-12-25, data commit cbab3a0) |
| `UK_TAX_2612` | `uk_hmrc` | published, with embeddings (2026-12-26, data commit 8bfeadd) |
| `SE_LAWS_2612` | `se_sfs` | published, with embeddings (2026-12-25, data commit af1f2bf) |

On publishing, add the registry files the dataset was built with to
`registry/published.yaml`: they are frozen from then on (`docs/pipeline/PROFILES.md` §7).
