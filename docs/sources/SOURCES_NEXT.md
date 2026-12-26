# SOURCES_NEXT.md — Ravel

Open regulation sources outside the US, surveyed 2026-11-21, to be added **one at a time**,
each by the process in `ADDING_A_SOURCE.md`:
each gets a corpus file, a profile and an XML dialect in YAML (`CLAUDE.md` rule 12), its
own `SOURCE_<ID>.md`, a full build, and a dataset. ✗ None is fetched yet unless its row
says so.

**Official sources only (2026-11-28).** Every row is published by the body that makes or
holds the text: a government, a legislature, a court, an official gazette or a state
open-data portal, or an intergovernmental body (UN, FAO, WIPO, OECD, WTO, the EU
institutions). Community uploads, scrapes, commercial sets, research corpora and
nonprofit mirrors (Hugging Face, Kaggle, Zenodo derivatives, LIIs not run by a state,
CourtListener, the Caselaw Access Project, MultiLegalPile) were removed: their provenance
is a copy, and a fork of our own published dataset appeared among them. A row that only
had a third-party route now names the official one, even where that is a web crawl.

| # | Source | Content | Bulk access | Format | Licence | Status |
|---|---|---|---|---|---|---|
| 1 | **Canada**, Justice Laws | federal Acts + regulations, consolidated, EN + FR | GitHub `justicecanada/laws-lois-xml`; point-in-time set too; every 2 weeks | XML, data dictionary at laws-lois.justice.gc.ca/eng/XML | Open Government Licence – Canada | 154,094 chunks; published with embeddings as `Azzindani/CA_LAWS_2611` (`SOURCE_CA_LAWS.md`) |
| 2 | **UK**, legislation.gov.uk | Acts + statutory instruments | research.legislation.gov.uk packaged sets; complete from 2011 | CLML XML (also Akoma Ntoso) | Open Government Licence v3 | Public General Acts, 250,244 chunks; published with embeddings as `Azzindani/UK_LAWS_2612` (`SOURCE_UK_LEGISLATION.md`); statutory instruments next |
| 3 | **France**, DILA LEGI | codes, lois, décrets, consolidated since 1945 | echanges.dila.gouv.fr, daily | XML, DTD LEGIFRANCE | Licence Ouverte 2.0 | 121,463 texts, 787,485 chunks; published with embeddings as `Azzindani/FR_LAWS_2611` (`SOURCE_FR_LEGI.md`) |
| 4 | **Japan**, e-Gov | all laws and ordinances | XML bulk zip, Law API v2 | law standard XML schema | government open data | 8,994 laws, 519,066 chunks; published with embeddings as `Azzindani/JP_LAWS_2611` (`SOURCE_JP_EGOV.md`) |
| 5 | **Germany**, gesetze-im-internet | > 6,000 federal laws + Verordnungen | `gii-toc.xml` index, one `xml.zip` per law | XML, `gii-norm.dtd` | free use; ✗ not the official text | 6,146 laws, 126,041 chunks; published with embeddings as `Azzindani/DE_LAWS_2611` (`SOURCE_DE_GII.md`) |
| 6 | **EU**, EUR-Lex | acts in force (CELEX sector 3), per language | data dump, needs EU Login | Formex XML | free reuse | taken through row 17 instead, no EU Login: `eu_lex` (`SOURCE_EU_LEX.md`) |
| 7 | **Spain**, BOE legislación consolidada | consolidated state laws, every version since first publication | open REST API `boe.es/datosabiertos/api/legislacion-consolidada`, `limit=-1` lists all | XML or JSON, ELI metadata, per-block text | BOE reuse conditions | 12,498 laws, 525,866 chunks; published with embeddings as `Azzindani/ES_LAWS_2611` (`SOURCE_ES_BOE.md`) |
| 8 | **Finland**, Finlex open data | statutes from 1987, treaties, authority regulations | keyless REST API `opendata.finlex.fi` (`lastSeen` cursor, 10 a page); daily zips (consolidated 4.1 GB, every version) | Akoma Ntoso XML | ✗ stated on the open-data pages (2026-12-05); statutes are not subject to copyright (404/1961, 9 §) | `fi_finlex` holds only the never-amended statutes, 47,244 chunks; the full set is **being fetched** (2026-12-25, `SOURCE_FI_FINLEX.md` §2) |
| 9 | **Taiwan**, 全國法規資料庫 | all central laws and orders (法律 + 命令) | data.gov.tw datasets 18289 / 18290 (sendlaw.moj.gov.tw, no answer from outside Taiwan on 2026-12-05); the same database's keyless OpenAPI `law.moj.gov.tw/api/Ch/{Law,Order}/XML` | XML in ZIP | Open Government Data Licence v1 | 8,283 texts in force, 170,329 chunks; published with embeddings as `Azzindani/TW_LAWS_2612` (`SOURCE_TW_LAW.md`) |
| 10 | **Norway**, Lovdata | current acts and central regulations | keyless API `api.lovdata.no`, list then get, tar.bz2 of XML | XML | NLOD 2.0 | 5,924 texts, 116,807 chunks; published with embeddings as `Azzindani/NO_LAWS_2612` (`SOURCE_NO_LOVDATA.md`) |
| 11 | **Austria**, RIS | Bundesrecht konsolidiert + Länder law | OGD API `data.bka.gv.at/ris/api/v2.6`, ✗ no zip dump | XML/JSON | CC BY 4.0 | **published**: federal law in force, 173,875 chunks from 157,619 provisions (1,357 metadata only, counted empty), `Azzindani/AT_LAWS_2612`, served in Vera's `std`: `at_ris` (`SOURCE_AT_RIS.md`). Länder law next |
| 12 | **Switzerland**, Fedlex | Classified Compilation (~17,000 acts), DE/FR/IT | SPARQL `fedlex.data.admin.ch/sparqlendpoint`; AKN only from 2022-05-30, opendata.swiss AKN set 1948-2018 | Akoma Ntoso XML, HTML, PDF | open data | candidate |
| 13 | **Poland**, Sejm ELI API | Dziennik Ustaw, Monitor Polski | `api.sejm.gov.pl/eli/acts/{DU}/{year}` | metadata JSON, text HTML/PDF | public | candidate; text mostly PDF |
| 14 | **Italy**, Normattiva | state legislation | Normattiva Open Data portal `dati.normattiva.it` (async API) | Akoma Ntoso XML | IODL 2.0 | candidate |
| 15 | **Netherlands**, BWB | ~40,000 national regulations | SRU service + KOOP repository, per-regulation `toestand` XML | BWB XML | CC0 | closed 2026-12-26: see "Closed" |
| 16 | **South Korea**, law.go.kr | all statutes, article by article | Open API (OC key), data.go.kr | XML | free use | candidate; no dump, list + detail |
| 17 | **EU**, Cellar SPARQL | EUR-Lex acts, all languages | `publications.europa.eu/webapi/rdf/sparql` lists item URLs, no EU Login reported | Formex XML, XHTML | free reuse | 29,396 English Formex packages, 290,367 chunks; published with embeddings as `Azzindani/EU_LAWS_2611` (`SOURCE_EU_LEX.md`) |
| 18 | **Brazil**, LexML / Normas.leg.br | federal norms since the Empire | Senate open data, LexML sitemap | LexML XML | open | candidate; bulk text to confirm |
| 19 | **New Zealand**, PCO | Acts, regulations | developer API (key), `.xml` per item | NZ legislation XML | API terms of use, to confirm | candidate |
| 20 | **Argentina**, InfoLEG | national laws, decrees, resolutions, dispositions | datos.gob.ar "Base Infoleg Normativa Nacional", zip + CSV; provincial norms in SAIJ set | CSV + text | open data | candidate; bulk zip |
| 21 | **Chile**, LeyChile (BCN) | all norms, versions since 1998 | web services (XML) + datos.bcn.cl SPARQL, JSON/RDF | XML, RDF | open data | candidate; XML export reported 401, to confirm |
| 22 | **Colombia**, SUIN-Juriscol | legislation 1821-present + case law | search portal; ✗ bulk found | HTML | free to consult | candidate; crawl only |
| 23 | **Estonia**, Riigi Teataja | gazette + consolidated acts, XML from 2010-11 | `riigiteataja.ee/avaandmed/` open-data directory; the Act requires API + bulk | XML | open data by law | candidate |
| 24 | **Czechia**, e-Sbírka | consolidated acts, legally binding e-edition since 2024 | open data + public API (vendor-stated) | to confirm | | candidate; docs to find |
| 25 | **Sweden**, Riksdagen SFS | consolidated statutes (SFS) + parliamentary documents | data.riksdagen.se API, per-document `sfs-YYYY-NNN`; dataset catalogue | XML, JSON | open data | `se_sfs`, 5,376 statutes in force, 125,171 chunks (2026-12-25), published as `Azzindani/SE_LAWS_2612` (`SOURCE_SE_SFS.md`) |
| 26 | **Denmark**, Retsinformation (Civilstyrelsen) | acts, executive orders, circulars | REST API `api.retsinformation.dk`, 1 call per 10 s | JSON, XML | retsinformation.dk terms | **next, when more data is wanted**: see "Kept for later" |
| 27 | **Ukraine**, Verkhovna Rada | legislation + draft laws, > 110 parliament data sets | data.rada.gov.ua | CSV, JSON, XML | open data | candidate |
| 28 | **China**, NPC national law database | national laws and regulations | flk.npc.gov.cn, Word download per document | DOCX | | candidate; crawl only |
| 29 | **Australia (NSW)** | in-force and repealed legislation | per-title XML, `/export/day` and `/export/week` | XML (ExchangeXml) | | candidate; run outside NSW business hours |
| 30 | **Australia (Queensland)** | legislation | free API, registration | | | candidate |
| 31 | **Australia (Commonwealth)**, Federal Register of Legislation | federal legislation | keyless REST API, JSON + documents | JSON, DOCX | | candidate; replaces "not bulk" note above |
| 32 | **Singapore**, Statutes Online | Acts, subsidiary legislation | ✗ API; scrape only | HTML | | weak candidate |
| 33 | **Ireland**, eISB | Acts 1922-present (SIs too) | ELI URI with `xml` suffix per Act; data.gov.ie listing | XML | Oireachtas PSI Licence (CC BY 4.0) | candidate |
| 34 | **Hong Kong**, e-Legislation (DoJ) | all current + past (from 1997) legislation, EN + Traditional Chinese | data.gov.hk ZIP packages by cap range; weekly XML list | HKLM XML in ZIP | data.gov.hk terms | `hk_elegislation`, English: 2,356 chapters and instruments in effect (817 not), 93,523 chunks; published with embeddings as `Azzindani/HK_LAWS_2612` (`SOURCE_HK_ELEGISLATION.md`) |
| 35 | **Canada (BC)**, BC Laws | all B.C. provincial legislation | CiviX API (XML, XPath) + REST API | XML | OGL-BC | candidate |
| 36 | **Lithuania**, TAR (Seimas) | Register of Legal Acts: objects, adopters, chronologies, texts | data.gov.lt dataset 2613 | open data formats | open data | candidate |
| 37 | **Luxembourg**, Legilux | national legislation | SPARQL endpoint (data.public.lu, Casemates) | RDF | CC BY 4.0 | candidate |
| 38 | **Portugal**, Diário da República | gazette from 1910, ELI URIs | `data.dre.pt/eli/...` | to confirm | | candidate; bulk to confirm |
| 39 | **Vietnam**, vbpl.vn | national legal documents, article-level since 2026 | MoJ web service `ws.vbpl.vn` (documented API) | XML/JSON | reported open | candidate |
| 40 | **Bangladesh**, Laws of Bangladesh (Ministry of Law) | Acts 1799-present | bdlaws.minlaw.gov.bd web | HTML | | candidate; crawl only |
| 41 | **Hungary**, Nemzeti Jogszabálytár | legislation in force | web only | HTML | | weak candidate |
| 42 | **Greece**, Diavgeia | every administrative act of the public sector | open API, no key for reading | XML/JSON | open | candidate; acts, ✗ statutes |
| 43 | **UAE**, UAE Legislation | federal legislation since 1971 | portal; MoJ API marketplace | | | weak candidate |
| 44 | **Qatar**, Al Meezan | laws since 1961, rulings, opinions | portal, no bulk (2015) | HTML | CC BY (2015) | weak candidate |
| 45 | **Saudi Arabia**, Bureau of Experts | laws in English translation | Word downloads per law | DOCX | | weak candidate |
| 46 | **Turkey**, Mevzuat Bilgi Sistemi | consolidated legislation | mevzuat.gov.tr web | HTML | | weak candidate |
| 47 | **Israel**, National Legislation Database | laws in force since the Mandate, Hebrew | portal | HTML | | weak candidate |
| 48 | **Canada, provinces**, official publishers | Ontario e-Laws (XML sitemap), Alberta King's Printer, LégisQuébec | each province's site; bulk to confirm | XML, HTML | per province | candidate; extends ca_laws |
| 49 | **US**, CFR annual editions (GovInfo) | every CFR title per year, 1996-present | govinfo.gov/bulkdata/CFR/<year>, zip per title | XML | public domain | point-in-time us_cfr |
| 50 | **Pakistan**, Pakistan Code (Ministry of Law) | federal Acts | pakistancode.gov.pk web | HTML, PDF | | candidate; to confirm |
| 51 | **Kenya**, Kenya Law (National Council for Law Reporting) | Laws of Kenya + judgments | kenyalaw.org web | HTML, PDF | | candidate; bulk to confirm |
| 52 | **India**, NyayKosh (law as code) | provisions, rules, penalties | open JSON APIs, no registration | JSON | to confirm | structured, ✗ full Acts |
| 53 | **Romania**, legislatie.just.ro (Ministry of Justice) | national legislation, consolidated | web + SOAP API that allows bulk (2015 report) | XML | no copyright, free reuse | candidate; API status to confirm |
| 54 | **Thailand**, central law system (DGA) | Thai legislation data | data.go.th dataset `law-portal-01` | to confirm | CC BY | candidate; contents to confirm |
| 55 | **Malaysia**, Laws of Malaysia (AGC) | federal Acts | lom.agc.gov.my | PDF | | weak; crawl only |
| 56 | **Uruguay**, IMPO (Centro de Información Oficial) | national legislation, decrees | impo.com.uy, JSON per norm (reported) | JSON (ISO-8859-1) | open data, attribution | candidate; API to confirm |
| 57 | **US, Arkansas**, administrative rules | the state's whole rules database | sos.arkansas.gov bulk download, by agency/chapter | to confirm | public | first state admin code with bulk |
| 58 | **Belgium**, Justel / Moniteur belge | consolidated acts since 1994; gazette since 1997 | ejustice.just.fgov.be web | HTML, PDF | | weak; no API found |
| 59 | **Slovakia**, Slov-Lex (Ministry of Justice) | legislation + court archives | obcan.justice.sk/opendata archives | to confirm | open data | candidate; API to confirm |
| 60 | **Malta**, Laws of Malta | national legislation, ELI adopted | legislation.mt | to confirm | | candidate |
| 61 | **US, Virginia**, Code of Virginia | state statutes | LIS data API, no key | JSON, XML, CSV | public | strong; state statutes |
| 62 | **US states**, statutes with bulk files | Utah (XML), New York (JSON API, free key), Michigan + Iowa (XML per chapter), California (yearly DB package) | per-state legislature sites | XML, JSON | per state | candidates; one profile each |
| 63 | **Georgia**, Matsne (Legislative Herald) | consolidated laws free; subordinate acts paid | matsne.gov.ge web + RSS feed of new documents | HTML, PDF | | candidate; crawl, English versions exist |
| 64 | **Bulgaria**, State Gazette | gazette PDFs, last 7 years; amendments, ✗ consolidated | dv.parliament.bg | PDF | free | weak |
| 65 | **Armenia**, ARLIS (Ministry of Justice, Official Bulletin) | all Armenian legal acts | arlis.am web, free, no registration | HTML | | candidate; no official bulk found |
| 66 | **Russia**, pravo.gov.ru (official publication portal) | federal legal acts | web, ✗ bulk, ✗ machine-readable (2015 review) | HTML | | weak |
| 67 | **Central Asia**, Kazakhstan Adilet, Uzbekistan Lex.uz, Kyrgyzstan CBD | national legislation databases | ministry open-data sections; data.egov.kz, data.gov.uz APIs | to confirm | | weak; no legislation API found |
| 68 | **US**, IRS Internal Revenue Manual | the IRS's internal procedures, per section | irs.gov/downloads/irm, zip per section | XML/HTML in zip | public domain | guidance, ✗ regulation; sits beside 26 CFR |
| 69 | **Sri Lanka**, Government Press + LawNet | Acts from 1980, bills from 2003, gazette from 2006 | documents.gov.lk; lawnet.gov.lk | PDF | | PDF; text quality to check |
| 70 | **Nepal**, Law Commission | prevailing laws, bills, archive | lawcommission.gov.np | PDF | | candidate; crawl |
| 71 | **Jordan**, open data portal | a few laws as PDFs | opendata.gov.jo | PDF | | weak |
| 72 | **UK**, HMRC internal manuals | every HMRC manual, section by section | GOV.UK Content API `/api/content/hmrc-internal-manuals/...` | JSON | OGL | **being fetched** (2026-12-25): `uk_hmrc`, 86,130 sections (`SOURCE_UK_HMRC.md`) |
| 73 | **Indonesia**, JDIH BPK | central + regional regulations with subject and theme metadata | peraturan.bpk.go.id (partial API, reported) | HTML, PDF | | cross-check id_reg metadata |
| 74 | **France**, LEGI vectorised | LEGI codes, laws, regulations pre-chunked and embedded | data.gouv.fr | Parquet | Licence Ouverte 2.0 | publisher to confirm as a state body; other model than ours |
| 75 | **US**, the Constitution (National Archives) | the Constitution and its 27 amendments | three web pages, archives.gov | HTML | public domain | `us_constitution`, 102 chunks embedded (2026-12-25), published as `Azzindani/US_CONSTITUTION_2612` (`SOURCE_US_CONSTITUTION.md`) |
| 76 | **EU**, treaties and Charter (Publications Office) | TEU, TFEU, protocols, Charter of Fundamental Rights | Cellar SPARQL, two packages | Formex XML | free reuse | `eu_treaties`, 809 chunks embedded (2026-12-25), published as `Azzindani/EU_TREATIES_2612` (`SOURCE_EU_TREATIES.md`) |
| 77 | **France**, BOFiP-Impôts (DGFiP) | the tax administration's binding commentary | one export, data.economie.gouv.fr | JSON holding HTML | Licence Ouverte 2.0 | guidance, ✗ law: `fr_bofip`, 95,092 chunks (2026-12-25), published as `Azzindani/FR_TAX_2612` (`SOURCE_FR_BOFIP.md`) |
| 78 | **Canada**, the Constitution Acts (Justice Laws) | 1867 and 1982, the Charter of Rights | laws-lois.justice.gc.ca, which answers the fetcher `403`; ✗ in the GitHub repository of row 1 | HTML | Open Government Licence – Canada | blocked (2026-12-25) |

**Candidates (rows 7-74, surveyed 2026-11-28 by web search, ✗ fetched).** Ranked for
Ravel by bulk access and structure: Spain, Finland, Taiwan and Norway have keyless bulk or
list-all endpoints and structured XML; Austria, Switzerland, Italy and the Netherlands
are structured but need per-document crawling; Poland's text is mostly PDF.

## Probed 2026-11-28: API and bulk sources whose text is not PDF

Every keyless API or bulk row above, and the court, bill and governance rows below, was hit
live (one listing or count request each, `curl`, a generic User-Agent). Rows whose text is
only PDF or DOCX were left out: their throughput is the VLM path's (`EXTRACTION.md` §2b).
Ranked by size. "Items" is what the publisher's own count says, so its unit differs by
source.

| rank | source (row) | items, as counted by the publisher | text format | access | note |
|---|---|---|---|---|---|
| 1 | Japan, Diet minutes (B7) | 11,263,964 speeches in 109,243 meetings | JSON | `kokkai.ndl.go.jp/api/speech`, keyless | debate, ✗ regulation; Japanese like jp_egov |
| 2 | Austria, RIS (11, C18) | Bundesrecht 442,345 · Landesrecht 282,531 · VwGH 358,176 · BVwG 293,108 · OGH/Justiz 138,550 · LVwG 78,931 · VfGH 24,199 | JSON metadata, XML/HTML text | OGD API v2.6, keyless | ~1.6M documents; German like de_gii |
| 3 | US, Federal Register (B2) | 22,854 daily issues | XML | govinfo bulkdata, keyless | the rulemaking behind us_cfr |
| 4 | Netherlands, Rechtspraak (C9) | 944,985 rulings (979,306 ECLIs) | XML | `data.rechtspraak.nl`, keyless | |
| 5 | France, DILA JORF · JADE · INCA · CAPP · CASS · KALI · CNIL · CONSTIT | dumps of 1.6 GB · 1.2 GB · 664 MB · 279 MB · 251 MB · 184 MB · 19 MB · 13 MB | XML, the LEGI family | `echanges.dila.gouv.fr/OPENDATA`, Freemium tar.gz | **in build**: JADE · CASS · CAPP · INCA · CONSTIT as `fr_juri` (1.19M decisions fetched, extracting); KALI built and published as `fr_kali` (`FR_AGREEMENTS_2611`, 216,697 chunks); JORF, CNIL fetched as `fr_jorf`, `fr_cnil` |
| 6 | UK, Parliament written questions + statements (B3) | 715,572 questions · 18,347 statements | JSON | questions-statements API, keyless | answers are ministers' text |
| 7 | US, bills + committee reports + Congressional Record (B1) | 292,495 bill versions · 162,851 reports · 6,051 daily Records | USLM XML, HTML/TXT | govinfo, `DEMO_KEY` for counts | |
| 8 | Netherlands, BWB (15) | 149,117 records | BWB XML | SRU `zoekservice.overheid.nl`, keyless | the SRU index takes `cql.allRecords` |
| 9 | Australia, Federal Register of Legislation (31) | 132,961 titles | JSON metadata; text as Word/EPUB | keyless OData API | text ✗ XML |
| 10 | UK, HMRC internal manuals (72) | 85,734 sections (+ 10,514 GOV.UK detailed guides) | JSON | GOV.UK search + content API, keyless | guidance |
| 11 | Switzerland, Fedlex (12) | 69,603 consolidations | Akoma Ntoso XML (from 2022), HTML | SPARQL, keyless | |
| 12 | EU, Cellar (17) | 65,019 acts in force | Formex XML, XHTML | SPARQL, keyless | the row 6 alternative without EU Login |
| 13 | Germany, rechtsprechung-im-internet (C3) | 61,148 decisions | XML zip per decision | `rii-toc.xml`, keyless | German like de_gii |
| 14 | Spain, BOE consolidated (7) | 12,498 laws | XML/JSON per block | REST, keyless; `limit=-1` caps at 10,000, page by `offset` | |
| 15 | Sweden, SFS (25) | 11,573 statutes | HTML/text | `data.riksdagen.se`, keyless | |
| 16 | Hong Kong, e-Legislation (34) · LegCo bills (B8) | 12 ZIPs by cap range · 6,896 bills | XML | data.gov.hk, OData | |
| 17 | Taiwan, laws + orders (9) | ZIPs of 6.1 MB + 25.8 MB | JSON | `law.moj.gov.tw/api/Ch/{Law,Order}/JSON`, keyless | |
| 18 | Norway, Lovdata (10) | 6 tar.bz2, 125 MB | XML | `api.lovdata.no/v1/publicData`, keyless | |
| 19 | Finland (8) · Ireland (33) · BC (35) · EU Parliament adopted texts (B4) · InforMEA (G4, 68 treaties) | answered; totals not given by the listing | AKN XML · XML · XML · HTML/DOC · JSON | keyless | size to count by paging |

**Did not answer as documented (2026-11-28).** Italy Normattiva (the portal is a web app;
API path to find) · Brazil LexML (bot check) and STJ (403) · Argentina InfoLEG (CKAN 500) ·
Ukraine Rada (timeout) · NSW (403) · Vietnam vbpl (anti-bot page) · Virginia LIS (no DNS
for the documented host) · Korea (OC key and a registered IP) · Estonia (web app, no
dump link found) · Denmark (answers; the `date` parameter takes `yyyy-MM-dd`, retry).
**Text is PDF, so out of this list:** Greece Diavgeia (3,135,037 decisions in the last
six months alone; text is the attached PDF) and US court opinions (2,191,822 packages).

**UK.** The bulk sets need an account from The National Archives (401 without one), so the
corpus is an incremental crawl of the public API at `Crawl-delay: 5`, resumable by rerunning
the fetch: the 17,561 Public General Acts first (done, `UK_LAWS_2612`), the 109,499
statutory instruments after, about 6 days at that rate (`SOURCE_UK_LEGISLATION.md` §2).

Not bulk: Australia's Federal Register of Legislation has a free OpenAPI, no bulk
download confirmed.


## Small global rules and official guidance, checked 2026-12-26

For a small addition beside the national laws: treaties, labour standards, tax and visa guidance. Each official site was asked once
or a few times (`ravel-fetch/1.0`): does it answer, what do its `robots.txt` and terms allow, how much is there. ✗ Nothing is
fetched as a corpus. **Chunks** are an estimate, characters measured on a sample / 1,500, ✗ a build's count. "Publish" is what the
site's own terms say of redistributing the text, as we do on Hugging Face; ✗ legal advice.

**Can be taken, and published:**

| # | Source | What is there | Access, format | Terms | Chunks, est. |
|---|---|---|---|---|---|
| S2 | **UK**, Immigration Rules (GOV.UK) | 100 parts and appendices, 2.85M characters | Content API, JSON, the `uk_hmrc` route | Open Government Licence v3 | `uk_immigration`, 2,414 chunks, published as `Azzindani/UK_IMMIGRATION_2612` (`SOURCE_UK_IMMIGRATION.md`) |
| S3 | **UK**, tax treaties (GOV.UK) | 172 entries: 169 texts in force as web pages, 113 as PDF only | web pages | Open Government Licence v3 | `uk_tax_treaties`, the web pages: 4,506 chunks, published as `Azzindani/UK_TAX_TREATIES_2612` (`SOURCE_UK_TAX_TREATIES.md`) |
| S4 | **Hague Conference** (HCCH) | 40 instruments in full | HTML, `Crawl-delay: 10` | reproduction allowed with the source named, ✗ commercial | `hcch`, 1,321 chunks, published as `Azzindani/HAGUE_CONVENTIONS_2612` (`SOURCE_HCCH.md`) |
| S5 | **US**, Internal Revenue Manual (row 68) | 1,185 zips, one a section; parts 4, 5, 8, 20, 21 and 25 deal with taxpayers | `irs.gov/pub/irm`, XML | US government work | `us_irm`, those six parts, 41,552 chunks, published as `Azzindani/US_TAX_2612` (`SOURCE_US_IRM.md`) |
| S6 | **EU Data Protection Board**, guidelines | 66 guidelines and recommendations, 53 taken; drafts left out | PDF, listed in the sitemap | reuse allowed, commercial too, with the source named | `edpb` (`SOURCE_EDPB.md`): ✗ taken after all, since it is PDF (the user, 2026-12-26); its files are deleted, never published |
| S7 | **Basel Framework** (BIS) | 124 chapters | HTML | redistribution allowed, ✗ commercial | `basel`, 4,742 chunks, published as `Azzindani/BASEL_FRAMEWORK_2612` (`SOURCE_BASEL.md`) |
| S14 | **WTO agreements** | 40 pages: the agreements in force | HTML | "legal texts are free for public use" | `wto`, 551 chunks, published as `Azzindani/WTO_AGREEMENTS_2612` (`SOURCE_WTO.md`) |
| S8 | **European Convention on Human Rights** (the Court) | 34 pages, 76,000 characters | one PDF | reproduction allowed free of charge with the source named | ✗ taken: `uk_legislation` holds its rights articles, Schedule 1 of the Human Rights Act 1998 |

**Closed 2026-12-26** (the user: close what needs permission). Reopened only if its reason goes:

| # | Source | Why |
|---|---|---|
| S1 | **ILO**, Conventions and Recommendations | the 2015 compilation needs the ILO's written permission (`ilo.org/rights-and-permissions`); NORMLEX answers `403` |
| S9 | **Ireland**, Acts as enacted (row 33) | no licence stated, and the text is as enacted, ✗ as amended |
| S10 S11 | **UN Treaty Collection** (G3) · **UN Charter**, Law of the Sea | the UN's site terms: personal, non-commercial use "without any right to resell or redistribute" |
| S12 S15 | **UNCITRAL** · **WHO** health regulations | PDF, and no reuse terms found |
| S13 | **WIPO treaties** (G2) | CC BY 4.0 covers new content under WIPO's name; the licence of the treaty texts is not stated |
| S16 | **Switzerland**, Fedlex (row 12) | `robots.txt` closes `/filestore/*`, where the texts are |
| | **Canada**, the Constitution | the official site answers `403` |
| C3 | **Germany**, federal court decisions (rechtsprechung-im-internet.de) | `robots.txt`: `Disallow: /` for all but the EU's `DG_JUSTICE_CRAWLER`. ! 1,673 of 85,384 were fetched before it was read; never published, deleted 2026-12-26 |
| 15 | **Netherlands**, BWB | `zoekservice.overheid.nl` (the SRU index) closes everything, and `wetten.overheid.nl` shuts out AI crawlers |

**Kept for later** (the user, 2026-12-26: no more data now). Allowed by the sites' `robots.txt`, ✗ fetched:

| # | Source | What is there | Fetch | What it would cost |
|---|---|---|---|---|
| 26 | **Denmark**, Retsinformation: laws and regulations (Lovtidende A) | 62,375 documents since 1852 in the sitemap; of 60 sampled, 15 in force (`<Status>Valid`) | `retsinformation.dk/sitemap.xml?page=1..21`, then `<address>/xml`: LexDania XML, no limit stated | about 8 GB of XML, since only the file says whether it is in force; then about 15,000 texts, 190,000 chunks (18,100 characters a text in force). ! No licence found on the site: to clear before publishing |
| 2 | **UK**, statutory instruments | 109,499 | the `uk_legislation` route, `Crawl-delay: 5` | about 6 days of fetching; Open Government Licence v3.0 |

**Not to be taken** (the site refuses, or its rules say no; ✗ worked around):

| Source | Why |
|---|---|
| **ICRC**, Geneva Conventions database | `robots.txt` shuts out AI training and dataset crawlers; the same treaties are in S10 |
| **African Union**, 94 treaties | `robots.txt` signals `ai-train=no, use=reference`, and a published dataset can be trained on |
| **InforMEA**, 68 environmental treaties (G4) | `robots.txt` closes the API (misspelt, `Disalow: /`), and the terms allow personal use only. Its treaty list gives titles and links |
| **UN Security Council** resolutions (G6) | `documents.un.org` closes the address that gives the text; `digitallibrary.un.org` closes its search. ! Five resolutions were read from the first before its `robots.txt` was |
| **FATF** · **International Court of Justice** (C16) · **Council of Europe** treaties · **UN human rights office** · **UNHCR** · **UN tax model** · **USCIS Policy Manual** | `403` |
| **ASEAN** agreements | redirects without end |
| **Estonia** (row 23) | a web app; no text without running it, open-data path not found |
| **Virginia** (row 61) | the host has no DNS entry from here, as on 2026-11-28 |

**Order**, smallest first, all of the first table (the user, 2026-12-26: "put all in the queue"). ! Treaties and guidance speak in broad words
and can push the law itself down, as HMRC's manuals did: each needs its question set and Vera's `set_back` rule tried before it is
served.

## Beyond regulations: courts, bills, rulemaking, governance

Surveyed 2026-11-28 by web search, ✗ fetched. A different document kind each, so each
needs its own profile (a judgment is not chunked like a statute).

| # | Source | Content | Access | Format | Licence | Note |
|---|---|---|---|---|---|---|
| C1 | **US**, federal court opinions (GovInfo USCOURTS) | opinions of federal appellate, district and bankruptcy courts | GovInfo collection + API | PDF, XML metadata | public domain | to confirm coverage |
| C2 | **France**, Judilibre (Cour de cassation) | ~534K Cassation rulings + appeal/first-instance courts | PISTE API (free key) | JSON | Licence Ouverte 2.0 | same language as fr_legi |
| C3 | **Germany**, rechtsprechung-im-internet | 7 federal courts (BVerfG, BGH, BVerwG, BFH, BAG, BSG, BPatG) | per-decision XML zip, XML from 2010 | XML | free reuse | portal to be replaced by the new federal system; closed 2026-12-26, see "Closed" |
| C4 | **EU**, CJEU via Cellar | judgments, orders, AG opinions | Cellar SPARQL + REST | XHTML, Formex | free reuse | no CURIA bulk |
| C5 | **ECHR**, HUDOC (European Court of Human Rights) | judgments, decisions, communicated cases | hudoc.echr.coe.int search | HTML, PDF | | no official bulk |
| C6 | **UK**, Find Case Law (TNA) | judgments + tribunal decisions | API + Atom feeds; bulk on request | LegalDocML XML | Open Justice Licence; computational use needs a licence | |
| C7 | **Indonesia**, Direktori Putusan MA | ~10.4M decisions | putusan3.mahkamahagung.go.id search portal | HTML, PDF | | no bulk; Indonesian like id_reg |
| C8 | **Japan**, 裁判所 判例検索 | Supreme Court + lower courts | search portal, PDF only | PDF | | national civil-judgment DB planned (Act No. 49 of 2025) |
| C9 | **Netherlands**, Rechtspraak Open Data | > 500,000 pseudonymised judgments, ECLI, citations | open API, no key; XML dump ended 2023 | XML | CC0 | |
| C10 | **Brazil**, STJ open data portal | case law, precedents, judgment sessions, e-gazette, full text | portal downloads | CSV, JSON | reuse incl. commercial | |
| C11 | **Brazil**, CNJ DataJud | procedural data, all courts | public API | JSON | | metadata, ✗ full text |
| C12 | **South Korea**, precedents | ~80K Supreme Court + lower + Constitutional Court | data.go.kr PrecedentInformationService; law.go.kr Open API | XML, JSON | precedents not copyrighted | |
| C13 | **Taiwan**, Judicial Yuan open data | judgments + 800 datasets | opendata.judicial.gov.tw, judgments need membership | JSON | OGDL-Taiwan 1.0 | |
| C14 | **Mexico**, SCJN Buscador Jurídico | rulings, theses (SJF) | bj.scjn.gob.mx open data section, API listed | JSON | | to confirm |
| C15 | **Spain**, CENDOJ | Supreme Court + higher courts | search, PDF; reuse by agreement | PDF | | no bulk |
| C16 | **ICJ**, International Court of Justice | every judgment, advisory opinion, order | icj-cij.org, PDF per decision | PDF | | crawl |
| C17 | **WTO**, dispute settlement documents | every DSU dispute since 1995 | data.wto.org | HTML, XLSX, DOCX | | |
| C18 | **Austria**, RIS Judikatur | VfGH, VwGH, OGH, BVwG (from 2014), Landesverwaltungsgerichte | same OGD API as row 11 | XML/JSON | CC BY 4.0 | German like de_gii |
| C19 | **Finland**, Finlex case law | KKO + KHO precedents, courts of appeal | opendata.finlex.fi (row 8) | XML | to confirm | |
| C20 | **Tanzania**, TanzLII (Judiciary + Attorney General) | judgments + legislation | website + APIs; bulk by email request | HTML, JSON | terms of use | bulk on request |
| C21 | **US**, GAO Comptroller General decisions | bid protests, appropriations law, 1989-2008 | GovInfo bulk; later on gao.gov | XML, PDF | public domain | |
| C22 | **US**, AG/BIA precedent decisions (EOIR) | immigration precedent decisions, by volume | justice.gov/open data.gov entry | PDF + listing | public domain | |
| C23 | **US**, NLRB Board decisions | every Board decision, searchable index | nlrb.gov; FOIA E-Library | PDF, HTML | public domain | no bulk found |
| C24 | **France**, Conseil d'État + administrative courts open data | all CE, CAA, TA decisions; CE daily since 2021 | opendata.justice-administrative.fr; data.gouv.fr monthly zip; JADE (DILA) | XML | Licence Ouverte | French like fr_legi |
| C25 | **Colombia**, Corte Constitucional relatoría | ~30,000 rulings (23K tutela, 7K constitutionality) | corteconstitucional.gov.co/relatoria HTML per ruling; statistics on datos.gov.co | HTML | public | crawl; Spanish |
| C26 | **Indonesia**, Mahkamah Konstitusi | constitutional review decisions; case statistics | mkri.id/perkara/persidangan/putusan; data.go.id statistics (JSON, XLSX) | PDF, JSON | public | Indonesian like id_reg |
| C27 | **Malaysia**, court judgments | Malaysian Judgments Portal (limited) + Federal Court grounds of judgment | judgments.my; kehakiman.gov.my | HTML, PDF | | |
| B1 | **US**, GovInfo bulk BILLS / BILLSTATUS | bills, status, public laws, Statutes at Large | govinfo.gov/bulkdata, by Congress | USLM XML | public domain | enrolled bills from the 113th |
| B2 | **US**, Federal Register + Regulations.gov | rules, proposed rules, notices; dockets + comments | GovInfo bulk XML; Regulations.gov API v4 (1,000/h) + bulk download | XML, JSON | public domain | 532,017 chunks; published with embeddings as `Azzindani/US_FR_2611` (`SOURCE_US_FR.md`) |
| B3 | **UK**, Parliament | bills, divisions, questions, SIs, treaties | developer.parliament.uk REST + SPARQL | JSON, RDF | Open Parliament Licence | |
| B4 | **EU**, Parliament open data | adopted texts, votes, documents | data.europarl.europa.eu API v2 (500 / 5 min) | JSON-LD | CC BY 4.0 | |
| B5 | **US**, Congress.gov API | bills, amendments, actions, text | api.congress.gov v3, api.data.gov key | JSON, XML | public domain | |
| B6 | **US**, United States Code (OLRC) | the whole Code per release point | uscode.house.gov zip per title or whole | USLM XML, XHTML, PDF | public domain | `us_code`, 53,274 chunks embedded (2026-12-25), published as `Azzindani/US_CODE_2612` (`SOURCE_US_CODE.md`) |
| B7 | **Japan**, Diet minutes (国会会議録) | every Diet session since 1947 | NDL API (kokkai.ndl.go.jp/api.html) | XML, JSON | to confirm | |
| B8 | **Hong Kong**, LegCo Bills Database | bills by session | OData API | XML, JSON | data.gov.hk terms | |
| B9 | **Israel**, Knesset open data | bills, votes, committees | Knesset OData API | XML, JSON | to confirm | |
| B10 | **EU**, Council public voting register | Council votes on legislative acts | consilium.europa.eu / data.europa.eu | CSV, JSON | EU open data | |
| G1 | **FAO**, FAOLEX | national legislation on food, agriculture, environment, ~200 countries; constitutions | open data CSV downloads | CSV + links | CC BY-NC-SA 3.0 IGO | metadata + summaries, multilingual |
| G2 | **WIPO Lex** | > 50,000 IP laws and treaties, 200 jurisdictions | search only, no bulk found | HTML, PDF | | |
| G3 | **UN Treaty Collection** | UNTS, League of Nations, MTDSG | search only | HTML, PDF | open access | |
| G4 | **InforMEA** | environmental treaties, decisions, national reports | OData API | JSON | GPL toolkit; harvest by agreement | |
| G5 | **UN General Assembly** resolutions | every GA resolution to the 80th session; 916,554 recorded votes | UN Digital Library CSV (record 4060945) | CSV | open | metadata; text via ODS |
| G6 | **UN Security Council** resolutions | every UNSC resolution | UN Digital Library + un.org/securitycouncil, PDF per resolution; ODS | PDF, MARC metadata | open access | |
| G7 | **US SEC**, EDGAR full-text search | filings + exhibits since 2001 | efts.sec.gov (10,000 hits per query); bulk submissions API | JSON | public | disclosures, ✗ regulation; low priority |
| G8 | **OECD**, Compendium of Legal Instruments | every OECD Decision, Recommendation, Declaration, in force or abrogated | legalinstruments.oecd.org, PDF per instrument | PDF | OECD terms | ~ 270 instruments; crawl |
| G9 | **EU DG Competition**, case data | antitrust, cartels, mergers, state aid, DMA, FSR cases | data.europa.eu, JSON updated daily | JSON | Commission reuse notice (commercial ok) | metadata + decisions links |
| G10 | **OECD**, tax treaty statistics + MLI matching database | > 5,300 bilateral treaties; MLI effect per treaty | oecd.org/tax/treaties | XLSX | OECD terms | metadata, ✗ treaty text |

Sources: open.canada.ca dataset ff56de85-f8b9-4719-8dff-ecf362adf0af ·
laws-lois.justice.gc.ca/eng/FAQ · research.legislation.gov.uk/data ·
data.gouv.fr/datasets/legi-codes-lois-et-reglements-consolides ·
laws.e-gov.go.jp/docs/law-data-basic/8529371-law-api-v1 · gesetze-im-internet.de/hinweise.html ·
eur-lex.europa.eu/content/help/data-reuse/reuse-contents-eurlex-details.html
