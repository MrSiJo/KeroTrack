# Changelog

## [1.4.0](https://github.com/MrSiJo/KeroTrack/compare/v1.3.0...v1.4.0) (2026-12-29)


### Features

* **buying:** add a hedged guide to when the price trigger might be reached ([fc544b7](https://github.com/MrSiJo/KeroTrack/commit/fc544b72379b24f36aa66bd4f09859a593e9e28e))
* **buying:** compare the buy trigger with the real price per litre ([d9b1305](https://github.com/MrSiJo/KeroTrack/commit/d9b13050c1a0ca8ecd52fa458a59b8b23be1efac))
* **buying:** explain delivery decisions and foreground the reserve forecast ([08c4ebc](https://github.com/MrSiJo/KeroTrack/commit/08c4ebce45673a6893e15abb7233943adbe41e3c))
* **buying:** gate scheduled quotes and publish dated display advice ([2ed12d5](https://github.com/MrSiJo/KeroTrack/commit/2ed12d5d377121155afb9dcf5f12d5b02e1b1017))
* compare hybrid and normal winter forecasts without changing buying advice ([cd46e70](https://github.com/MrSiJo/KeroTrack/commit/cd46e700498a7b6fdfdbe9f585d1f36972aa3a0c))
* **dashboard:** centre the tank, reserve forecast and daily price history ([522cbd3](https://github.com/MrSiJo/KeroTrack/commit/522cbd32a97116d3dea5954a95449fc747e7a715))
* **forecast:** draw a dotted usage trend through sensor glitches ([7848a74](https://github.com/MrSiJo/KeroTrack/commit/7848a743d6ce106b5def7df3ad4854ed5cc049b6))
* **forecast:** drive the usage trend from the Nest heating model ([2c3046b](https://github.com/MrSiJo/KeroTrack/commit/2c3046b4782680544551c4e8721c72fbf10e1661))
* **history:** reconcile usage across refills and simplify charts and filters ([8357b9b](https://github.com/MrSiJo/KeroTrack/commit/8357b9b0a1b4e2e7c062e8f349cd4e07afb3693a))
* **level:** smooth tank displays with a 24-hour trimmed mean and preserve raw detection ([ffa8537](https://github.com/MrSiJo/KeroTrack/commit/ffa8537265211cfd76fa5187243fa7f8322a4e59))
* **mcp:** add bearer token file and CLI ([606eed4](https://github.com/MrSiJo/KeroTrack/commit/606eed4fd457a6d9ac30d0bfc34052172a3bb876))
* **mcp:** add read functions for status, buying and history ([440a1b5](https://github.com/MrSiJo/KeroTrack/commit/440a1b596c00383ed12e22f38dfaf661da9f9943))
* **mcp:** expose eight read only tools ([9843fe5](https://github.com/MrSiJo/KeroTrack/commit/9843fe559d333cb922c1623aaa51679dfafc5920))
* **mcp:** label every tool as read only, safe to repeat and closed ([52f7707](https://github.com/MrSiJo/KeroTrack/commit/52f7707e44808929e7b44588aa374351be4158f7))
* **mcp:** serve a token gated MCP endpoint ([483dae9](https://github.com/MrSiJo/KeroTrack/commit/483dae99874ad93bb42e9faccb8e40934d1bfe78))
* **quotes:** add The Heating Oil Company, NWF, Western Fuel and BoilerJuice quotes ([8a1dbc7](https://github.com/MrSiJo/KeroTrack/commit/8a1dbc75dbf4bd40a884ace00fcec5de15251279))
* **settings:** organise setup, preferences and sensor diagnostics ([897fd0c](https://github.com/MrSiJo/KeroTrack/commit/897fd0c4b959aa8659ccbe37494700d8e7de887c))
* tank depth profile, confirmed refills, history rebuild and sensor watchdog ([7c12f42](https://github.com/MrSiJo/KeroTrack/commit/7c12f420313ef60d91b72e01bcba4f1b69a119ff))
* **ui:** adapt navigation and reading status to phones and desktop ([983710c](https://github.com/MrSiJo/KeroTrack/commit/983710c7e9934c96e18c8196f7b70e771ab2fa71))
* **ui:** name the new quote suppliers on the Buying page ([62666d3](https://github.com/MrSiJo/KeroTrack/commit/62666d3323ea214daf932016993f942459dbaad9))
* **ui:** reorder the Buying quotes table to read towards the total ([9320c86](https://github.com/MrSiJo/KeroTrack/commit/9320c869be3078f2bd8fd977c874fa483bbf5f0d))
* **ui:** show the all in price per litre on the Buying quotes table ([511bc97](https://github.com/MrSiJo/KeroTrack/commit/511bc97f0bf7c39ceaf046b9fbc327195d45fdcb))


### Bug Fixes

* **buying:** keep the all in best price to 4 decimals ([02964af](https://github.com/MrSiJo/KeroTrack/commit/02964af8126b7a63a0dd04f2bab82bdfb4cf60a7))
* **ingest:** trust a rise after a sensor gap only when delivery sized ([2ecc13a](https://github.com/MrSiJo/KeroTrack/commit/2ecc13a44588f08b217a56bbe1dda316d2f244ff))
* **mcp:** clean supplier delivery text before returning it ([bf8ed09](https://github.com/MrSiJo/KeroTrack/commit/bf8ed09100ead77c530c49bb8e665f494f4f9f64))
* **mcp:** hide since refill figures only when a newer delivery is known ([3b9ab4f](https://github.com/MrSiJo/KeroTrack/commit/3b9ab4f9955e93532ca9c5615bb5961218445313))
* **mcp:** keep answers true when data is missing or old ([47e207d](https://github.com/MrSiJo/KeroTrack/commit/47e207decd1e363ea924d9d634b302c22bcc0e91))
* **mcp:** refuse requests that would hold up a stop ([f3e49c5](https://github.com/MrSiJo/KeroTrack/commit/f3e49c50a7bd1a017f9b90b41f2680dfacb4c9e5))
* **mcp:** return named columns only and state the price basis ([b39d033](https://github.com/MrSiJo/KeroTrack/commit/b39d0332270cbc3d11d127054d46694a509a7b05))
* **mcp:** say what a null means and when no target is set ([6c45059](https://github.com/MrSiJo/KeroTrack/commit/6c4505986194b2bc7431d15eff6ad44b268d9bcf))
* **quotes:** label The Heating Oil Company's headline offer "Standard" ([f76e37d](https://github.com/MrSiJo/KeroTrack/commit/f76e37dcf252629e5426e70dff3a6a16b867d0ee))
* **quotes:** poll suppliers concurrently, never retry email suppliers, chart best per day ([8f74478](https://github.com/MrSiJo/KeroTrack/commit/8f74478aae8908a711f556054fbbe586f02cd738))

## [1.3.0](https://github.com/MrSiJo/KeroTrack/compare/v1.2.0...v1.3.0) (2026-10-05)


### Features

* **analysis:** daily usage bucketing and k calibration fit ([faa78aa](https://github.com/MrSiJo/KeroTrack/commit/faa78aa4c4e295d00257cd08eb06503b18ff334e))
* **analysis:** hot water litres from the boiler schedule ([fdd9408](https://github.com/MrSiJo/KeroTrack/commit/fdd94089bed4f8774b12c04518443243f3f063cd))
* **analysis:** Nest heating hours as the heating signal ([a3d5cbd](https://github.com/MrSiJo/KeroTrack/commit/a3d5cbd0eaae7a9fd673ab5dc4b86d8bb48991b2))
* **buying:** buy signal state machine ([3c56778](https://github.com/MrSiJo/KeroTrack/commit/3c5677869f6c63ff5ac04f37fafa47d39cf25685))
* **buying:** supplier quote store, daily buying job, buy signal alerts and /api/buying ([9c2f164](https://github.com/MrSiJo/KeroTrack/commit/9c2f164f323a8f743ad9728a10eb00fa760a117a))
* **db:** ensure_columns migration step and new nullable columns ([3607a8a](https://github.com/MrSiJo/KeroTrack/commit/3607a8ac8f7ce72d6d0e9a0efe860d8a296a2c8b))
* **logging:** configure root logging from bootstrap log_level ([0914ac7](https://github.com/MrSiJo/KeroTrack/commit/0914ac707c979301ee99721fe69ffc0945eafcfe))
* **projection:** seasonal runway service; analysis uses hot water schedule and fitted heating model ([f169bfc](https://github.com/MrSiJo/KeroTrack/commit/f169bfcb50754f20f43ef8e64766fda683ed807e))
* **projection:** seasonal runway simulation and order by date ([6ba0034](https://github.com/MrSiJo/KeroTrack/commit/6ba0034fd423b2e44d3bf95e93d9828d70efcb08))
* **quotes:** supplier quote models and Home Fuels Direct provider ([3474883](https://github.com/MrSiJo/KeroTrack/commit/34748837c0085d02beb5dab9b58520c177f34dbd))
* **settings:** buying and projection settings, named weekday crons, daily notifier ([d04d547](https://github.com/MrSiJo/KeroTrack/commit/d04d54765c41ccf90e921751f889a680ffbd079a))
* **ui:** one order countdown everywhere; Buying is prices, Forecast is the runway ([1d56d9a](https://github.com/MrSiJo/KeroTrack/commit/1d56d9aadedf645b1537ef7fdc4602fd087663ec))


### Bug Fixes

* **analysis:** calibrate free fit on monthly aggregates; keep the first partial cost period ([5fc4cc2](https://github.com/MrSiJo/KeroTrack/commit/5fc4cc268eeaceaead4d1b39aeea4f6af5062069))
* **buying:** final review fixes ([537ee11](https://github.com/MrSiJo/KeroTrack/commit/537ee1128cf9b655b6908da692ac9dd63c29c7a9))
* **cost:** anchor cost periods on the refill log, snapped to the real level jump ([69c483e](https://github.com/MrSiJo/KeroTrack/commit/69c483ee667699517535963afca858bb0183784f))
* **deps:** pin pydantic-core 2.46.5 to match pydantic 2.13.5; regenerate frontend lock ([0d859a8](https://github.com/MrSiJo/KeroTrack/commit/0d859a8f4b89254f083736dbe5abd8a8489ccc41))
* **notifier:** daily notifier cron, migrate untouched cron defaults, generic apprise send ([e08a056](https://github.com/MrSiJo/KeroTrack/commit/e08a05613e73f9866d281ec106b6c701586188fe))
* **settings:** surface rejected saves; allow LAN notification targets ([ba411b7](https://github.com/MrSiJo/KeroTrack/commit/ba411b77547b5c97594e0071098032fb1036f49b))
* **ui:** CSP hash for SvelteKit's inline bootstrap script ([777ea04](https://github.com/MrSiJo/KeroTrack/commit/777ea04bc7b4236873d39a5da033024a5b8823bf))

## [1.2.0](https://github.com/MrSiJo/KeroTrack/compare/v1.1.0...v1.2.0) (2026-07-08)


### Features

* **ingest:** archive raw Watchman Sonic MQTT payloads ([b834035](https://github.com/MrSiJo/KeroTrack/commit/b8340351d43e48b179d8c519a44001017acedf2c))
* **security:** nginx security headers + XFF hardening (KERO-M5) ([e6a1e47](https://github.com/MrSiJo/KeroTrack/commit/e6a1e47e356670e970353db40b5ee6674be65bcb))
* **security:** rate-limit change-password endpoint (KERO-M5) ([ba89e37](https://github.com/MrSiJo/KeroTrack/commit/ba89e37eb018d4fe604aa60feacfbfe413c2a103))
* **security:** SSRF guard for operator-set URLs (KERO-M5) ([63e0dfd](https://github.com/MrSiJo/KeroTrack/commit/63e0dfdd82a3f4169ee90b70454b854c5376273e))


### Bug Fixes

* aggregate per-reading HDD into daily hdd_data rows (KERO-H1) ([3aae742](https://github.com/MrSiJo/KeroTrack/commit/3aae7428310dc70da6bce65b48caf8b1f1c22999))
* close SettingsService.get cache race (KERO-L3) ([fe7f98c](https://github.com/MrSiJo/KeroTrack/commit/fe7f98cd4838f74b39c3ad298c189628eefd4b11))
* **deps:** bump frontend deps to clear Dependabot alerts ([bac051a](https://github.com/MrSiJo/KeroTrack/commit/bac051a58608a9d844fd635264a953b499de54ff))
* document real rate-limit keying; expose FORWARDED_ALLOW_IPS knob (KERO-H2) ([d1f3c8f](https://github.com/MrSiJo/KeroTrack/commit/d1f3c8f4cb33465ce8997b397cc5b5d16a1dc7f5))
* **ingest:** suppress refill/leak flags on Watchman Sonic multipath misreads ([e29098e](https://github.com/MrSiJo/KeroTrack/commit/e29098ea12c71e4d3658e1be285c6d44cc6a5ba7))
* move blocking notify and DNS lookups off the event loop (KERO-M1) ([90d702e](https://github.com/MrSiJo/KeroTrack/commit/90d702e20b0c71cff532bdedd79ba3f24fd9b7af))
* name detect_refill's air-gap threshold (KERO-L7) ([136939d](https://github.com/MrSiJo/KeroTrack/commit/136939d8b39e62d10fa4ed918ada890900a60395))
* **noise:** catch 60min+jitter spikes, drop noisy rows from walkers, clean orphan periods ([cf2b13b](https://github.com/MrSiJo/KeroTrack/commit/cf2b13b6e54e43dfcf4944054ae90b57f69f31e3))
* **noise:** chain through suppressed rows so multi-reading drifts get marked ([58af3c2](https://github.com/MrSiJo/KeroTrack/commit/58af3c2eddc8e4622648aa73401ef512fedbc850))
* **noise:** direction-aware sanity gate + manual-log refill anchor ([a2d9974](https://github.com/MrSiJo/KeroTrack/commit/a2d9974bb524e6af41a9bc0d6c51906fbd8fb594))
* **noise:** keep sanity bound active across chain-noise gaps ([9785a37](https://github.com/MrSiJo/KeroTrack/commit/9785a37893ca7e83fb8d34b9f27108fc9af8318e))
* **noise:** order analysis_results by latest_analysis_date, not latest_reading_date ([56e1da9](https://github.com/MrSiJo/KeroTrack/commit/56e1da9160aa7fa8b5326e332e21eb8689998eb8))
* **noise:** skip noise_suppressed rows when picking 'latest reading' ([650016b](https://github.com/MrSiJo/KeroTrack/commit/650016bb5be7334b4eb90fd30a62518b159ccfd7))
* pin backend deps via constraints; cache Docker dep layer (KERO-M4) ([91e2bb7](https://github.com/MrSiJo/KeroTrack/commit/91e2bb7e282b4c991e87e0bce65e2aadbbb54d8c))
* price-fetch failure cooldown; derive cache path from DB dir (KERO-M3) ([7c34a68](https://github.com/MrSiJo/KeroTrack/commit/7c34a686f35cf8f600f5def02ad9b202db20347e))
* raw-capture retention sweep; upsert cost_analysis per day (KERO-L5) ([9a667fd](https://github.com/MrSiJo/KeroTrack/commit/9a667fd8036687db7d17f63770566d03c67cfec2))
* real source for upcoming_month_hdd (KERO-L8) ([3bbd22d](https://github.com/MrSiJo/KeroTrack/commit/3bbd22df41c1ae1291cc06c63ae08ed679ec6744))
* remove dead code (KERO-L1) ([6708f42](https://github.com/MrSiJo/KeroTrack/commit/6708f420c2502ca823bf42eed8ee2cd3e6870b10))
* return 503 from /api/health when degraded (KERO-M2) ([6bb371d](https://github.com/MrSiJo/KeroTrack/commit/6bb371df30204e22f8a9e6f46393344128ec60a5))
* share ECharts lifecycle via useEchart helper (KERO-L4) ([04d6a99](https://github.com/MrSiJo/KeroTrack/commit/04d6a99379f5d9b21442a4639aa13746d9a85b3b))
* share trusted-readings clause across analysis and notifier (KERO-H3) ([97415a3](https://github.com/MrSiJo/KeroTrack/commit/97415a3389bba5f51f917e3bc40bde35c3fb1271))
* single pytest config, drop stale warning filters (KERO-L2) ([5eeac04](https://github.com/MrSiJo/KeroTrack/commit/5eeac04e69551dc0a7c09da0703a784a990008d4))
* UI healthcheck probes 127.0.0.1 instead of localhost ([a2f7c75](https://github.com/MrSiJo/KeroTrack/commit/a2f7c75988b0fecc7b23fdadeb6350c63264a9f5))
* validate refill_date as YYYY-MM-DD HH:MM:SS at entry (KERO-L6) ([e09909b](https://github.com/MrSiJo/KeroTrack/commit/e09909b653f15e16c6c5496b4c02f2ef63d2e14a))

## [1.1.0](https://github.com/MrSiJo/KeroTrack/compare/v1.0.1...v1.1.0) (2026-05-09)


### Features

* **mqtt:** add topic_readings_publish setting + LilyGO-shaped subscribe default ([e7b4c03](https://github.com/MrSiJo/KeroTrack/commit/e7b4c036671e0bdf85defe70426f9f67a6bcca6e))

## [1.0.1](https://github.com/MrSiJo/KeroTrack/compare/v1.0.0...v1.0.1) (2026-05-09)


### Bug Fixes

* **ci:** drop paths-ignore from build-images so tag pushes always trigger ([f357d2d](https://github.com/MrSiJo/KeroTrack/commit/f357d2d2eeb443cad9e9d1e429328f55b0598e3a))

## 1.0.0 (2026-05-09)


### Features

* **auth:** Phase 2.5 — argon2id session-cookie auth + security hardening ([3138b64](https://github.com/MrSiJo/KeroTrack/commit/3138b645e2a2e5842d75b5ce3ed8a7cdb4d68e4e))
* **ui:** post-setup onboarding wizard — MQTT, tank, boiler ([b1a0362](https://github.com/MrSiJo/KeroTrack/commit/b1a0362e79d9328d0f935f6c18fda8dda5d2763f))
* **ui:** Records page filter bar — date range + litres/%/used/temp/refill/leak ([e30b070](https://github.com/MrSiJo/KeroTrack/commit/e30b0706a3da49221170ac4c2ceb5a430313361f))


### Bug Fixes

* avg_daily uses simple 7-day delta (not per-pair walker sum) ([bc64d8a](https://github.com/MrSiJo/KeroTrack/commit/bc64d8a09030cbbbb8ced2149dd8734cd3e36dff))
* cost.py per-pair walker also uses net × time-weighted PPL ([60e02dc](https://github.com/MrSiJo/KeroTrack/commit/60e02dce1d7d50816f60fdbf9476b7fe529f9313))
* trends 90d/365d 422, forecast horizon clip, hw-split label ([e74d762](https://github.com/MrSiJo/KeroTrack/commit/e74d76210c01b880942b0c7d03aefaa2c79271f1))
* trends/costs/forecast chart data windows + math ([b0c0b17](https://github.com/MrSiJo/KeroTrack/commit/b0c0b1774ee171ccf93a2596f8b9b5d028625c7b))
* **ui:** TankHeroPanel — tank/bars wrapper width + cost-to-fill string coercion ([9d72dfb](https://github.com/MrSiJo/KeroTrack/commit/9d72dfb06157a2e3a502332be112ad62e286b050))
* **ui:** tighten first-run wizard so a fresh deploy doesn't trip on stale defaults ([f250ad3](https://github.com/MrSiJo/KeroTrack/commit/f250ad35195074d36df85535207c0f13fc631d35))
* **ui:** Trends loadYear uses desc order so the heatmap shows recent months ([982356d](https://github.com/MrSiJo/KeroTrack/commit/982356df7164ee47320bdfbe4fa32e6a55393419))
