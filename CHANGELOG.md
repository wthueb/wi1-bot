# Changelog

## [5.1.0](https://github.com/wthueb/wi1-bot/compare/v5.0.0...v5.1.0) (2026-12-17)


### Features

* **webhook:** manual interaction notifications for stalled importPending events ([64f99b7](https://github.com/wthueb/wi1-bot/commit/64f99b724470f609503271806d6db2d54c6e72ff))

## [5.0.0](https://github.com/wthueb/wi1-bot/compare/v4.9.0...v5.0.0) (2026-12-13)


### ⚠ BREAKING CHANGES

* manual interaction required pushover notifications

### Features

* add external_url to arr instance configuration ([86c4418](https://github.com/wthueb/wi1-bot/commit/86c441875213e80e8a0a7849aa9c32b6a566be89))
* manual interaction required pushover notifications ([77b2098](https://github.com/wthueb/wi1-bot/commit/77b209852b124a752716a74851530a10aaa5207c))


### Bug Fixes

* **transcoder:** handle malformed utf-8 from ffmpeg, don't output error log on SIGTERM ([38a62bd](https://github.com/wthueb/wi1-bot/commit/38a62bd75ffbb3608513094f606c9cc60c958b5b))
* **webhook:** output warning log when job expires ([e9fc9b1](https://github.com/wthueb/wi1-bot/commit/e9fc9b1315a4c89ab5be06c2ba8953849527a5aa))

## [4.9.0](https://github.com/wthueb/wi1-bot/compare/v4.8.0...v4.9.0) (2026-10-01)


### Features

* imdb popular list filtered by languages ([c175fb4](https://github.com/wthueb/wi1-bot/commit/c175fb4ce29643bf071f729458a22be52b694e57))
* only queue cleanup automatic downloads ([336b539](https://github.com/wthueb/wi1-bot/commit/336b539d7f254ab6ec1121c52eaab55fd4e1e87d))


### Bug Fixes

* also cleanup quality/revision downgrade failed imports ([3a1771a](https://github.com/wthueb/wi1-bot/commit/3a1771a74978a8e721788f870362c07e51caf2aa))
* remove transcode-item script startup error ([0291e5f](https://github.com/wthueb/wi1-bot/commit/0291e5f8a202f52ea7d85ba5b39c6930c5332b1a))

## [4.8.0](https://github.com/wthueb/wi1-bot/compare/v4.7.0...v4.8.0) (2026-08-13)


### Features

* transcode-item looks up content information ([eae0e2f](https://github.com/wthueb/wi1-bot/commit/eae0e2f6509a6d46d36f4c6d476f31f22de4affd))

## [4.7.0](https://github.com/wthueb/wi1-bot/compare/v4.6.0...v4.7.0) (2026-08-12)


### Features

* automatically ignore custom format downgrades ([aa23cea](https://github.com/wthueb/wi1-bot/commit/aa23cea20beac223ab5503811875aee27e58f6c3))

## [4.6.0](https://github.com/wthueb/wi1-bot/compare/v4.5.0...v4.6.0) (2026-08-12)


### Features

* proxy autobrr pushes ([672af72](https://github.com/wthueb/wi1-bot/commit/672af7207bf2f28ca9f8e09e09bda851ffaab98e))
* wi1-bot-webhook docker healthcheck ([95551bb](https://github.com/wthueb/wi1-bot/commit/95551bbdff3c6f8e226a98c93468d7c2162c14df))


### Bug Fixes

* pin linuxserver/ffmpeg to 8.1.2 ([9d01c44](https://github.com/wthueb/wi1-bot/commit/9d01c4412e69cdbadfc68fc6d26943237762493d))
* save transcoder logs on all failures ([ebf0724](https://github.com/wthueb/wi1-bot/commit/ebf0724d438807a68b91bcd4b3c8b256f1a7f7b4))

## [4.5.0](https://github.com/wthueb/wi1-bot/compare/v4.4.0...v4.5.0) (2026-08-06)


### Features

* !leaderboard command ([00d5790](https://github.com/wthueb/wi1-bot/commit/00d57901501fbca57339539cda3b23c2640e3f5e))
* !notify command + bell-react download notifications ([4f92b42](https://github.com/wthueb/wi1-bot/commit/4f92b4298e61dcbda7fa2dbf17106fdf778e65a0))
* !settings command for per-user preferences ([20ae37e](https://github.com/wthueb/wi1-bot/commit/20ae37ead3616fa7a04c6a144cc94c09868d15ef))
* per-bot sqlite database with alembic migrations ([10e6cee](https://github.com/wthueb/wi1-bot/commit/10e6cee9aa0a86f006bb43200d7c36be07135c25))
* per-episode notifications for subscribed shows ([#41](https://github.com/wthueb/wi1-bot/issues/41)) ([f843d6b](https://github.com/wthueb/wi1-bot/commit/f843d6bfe9f2ae669e240a1047fb163f6c694210))
* view your notification subscriptions ([9356645](https://github.com/wthueb/wi1-bot/commit/9356645eeaadf7693c6813b02c9cbc7a6d8e7b18))

## [4.4.0](https://github.com/wthueb/wi1-bot/compare/v4.3.0...v4.4.0) (2026-07-31)


### Features

* new !showtags command + admin help panel ([#29](https://github.com/wthueb/wi1-bot/issues/29)) ([c8675ae](https://github.com/wthueb/wi1-bot/commit/c8675aef948040d224d2db3038d6016fec316865))
* prometheus metrics ([c9760a8](https://github.com/wthueb/wi1-bot/commit/c9760a8fdef627dcc712070bc2f9a97032066c9d)), closes [#27](https://github.com/wthueb/wi1-bot/issues/27)


### Bug Fixes

* **perf:** optimize !quotas performance ([#28](https://github.com/wthueb/wi1-bot/issues/28)) ([e2e2549](https://github.com/wthueb/wi1-bot/commit/e2e2549713f8be9021c116dbbb243d472e8e406c))

## [4.3.0](https://github.com/wthueb/wi1-bot/compare/v4.2.2...v4.3.0) (2026-07-18)


### Features

* add !movieinfo and !showinfo commands + react to request ([#25](https://github.com/wthueb/wi1-bot/issues/25)) ([f10251f](https://github.com/wthueb/wi1-bot/commit/f10251f2daee90b48638ec9531b71ef501441154))


### Bug Fixes

* invalid return value on import complete ([06182cc](https://github.com/wthueb/wi1-bot/commit/06182cca3852a76e3d6ae6c6e495630937852447))

## [4.2.2](https://github.com/wthueb/wi1-bot/compare/v4.2.1...v4.2.2) (2026-07-17)


### Bug Fixes

* remove invalid characters from add-tag/!addtag ([7d23567](https://github.com/wthueb/wi1-bot/commit/7d235679fbff60e8dbe42b83cae3223447ace3c6))

## [4.2.1](https://github.com/wthueb/wi1-bot/compare/v4.2.0...v4.2.1) (2026-07-17)


### Bug Fixes

* debug logs for ignored known event types ([01d2c13](https://github.com/wthueb/wi1-bot/commit/01d2c13d5844db509aa7943a7b124f70fc9f2567))
* ignore On Import Complete events ([9917a32](https://github.com/wthueb/wi1-bot/commit/9917a3296c22ed31478f067b1ce7cf507c66ecf5))

## [4.2.0](https://github.com/wthueb/wi1-bot/compare/v4.1.0...v4.2.0) (2026-07-16)


### Features

* display downloaded/monitored state in `!addmovie` / `!addshow` ([#15](https://github.com/wthueb/wi1-bot/issues/15)) ([249dc22](https://github.com/wthueb/wi1-bot/commit/249dc2224ca16c5fb470f36d8f69c874e8869086))

## [4.1.0](https://github.com/wthueb/wi1-bot/compare/v4.0.2...v4.1.0) (2026-07-16)


### Features

* define heartbeat interval and missed heartbeats on webhook ([2d9c7da](https://github.com/wthueb/wi1-bot/commit/2d9c7da62c8e3e4c72ef69c5e8cd59481e8031c0))


### Bug Fixes

* transcode queue ids properly autoincrement, never duplicating ([3be995f](https://github.com/wthueb/wi1-bot/commit/3be995f9ec1d0b7bd1857e43abbb2b933e20ee78))

## [4.0.2](https://github.com/wthueb/wi1-bot/compare/v4.0.1...v4.0.2) (2026-07-16)


### Bug Fixes

* log job and worker ids in transcode process ([d929ff3](https://github.com/wthueb/wi1-bot/commit/d929ff32b4cdc9f71e2b367ad5a956d7ee25e085))

## [4.0.1](https://github.com/wthueb/wi1-bot/compare/v4.0.0...v4.0.1) (2026-07-16)


### Bug Fixes

* create log dir if it doesn't exist ([6a0984a](https://github.com/wthueb/wi1-bot/commit/6a0984a3f1540d5cc55b21bbdfb8b79f1ed28cfc))

## [4.0.0](https://github.com/wthueb/wi1-bot/compare/v3.7.0...v4.0.0) (2026-07-16)


### ⚠ BREAKING CHANGES

* split bot, webhook, and transcoder into their own separate services/images
* rename main -> master

### Bug Fixes

* cleanup log fields for better cardinality ([3ff434f](https://github.com/wthueb/wi1-bot/commit/3ff434fffa814fb29a303f3b1fe92f3b4b10f595))


### Miscellaneous Chores

* rename main -&gt; master ([96a0ed0](https://github.com/wthueb/wi1-bot/commit/96a0ed005fa7f71f07302e614179946d0bd70e76))


### Code Refactoring

* split bot, webhook, and transcoder into their own separate services/images ([18c9964](https://github.com/wthueb/wi1-bot/commit/18c99640eeac082eb273e3c0a3fb1fe3de94972b))

## [3.7.0](https://github.com/wthueb/wi1-bot/compare/v3.6.0...v3.7.0) (2026-07-10)


### Features

* add configurable log format (logfmt or json) ([77e0bdd](https://github.com/wthueb/wi1-bot/commit/77e0bddf24ae85d0d3225893263e885b384e0d72))

## [3.6.0](https://github.com/wthueb/wi1-bot/compare/v3.5.0...v3.6.0) (2026-07-10)


### Features

* keep original language audio/subtitles when transcoding ([a190c53](https://github.com/wthueb/wi1-bot/commit/a190c538ee4be8dadfc10eb35bfb24853ea929c5))
* try optional fallback transcoding parameters if initial transcode fails ([892db5d](https://github.com/wthueb/wi1-bot/commit/892db5d0c1916ae51e63fe66b67e8613d62a06a3))


### Bug Fixes

* make hwaccel per-profile instead of global ([0e099ba](https://github.com/wthueb/wi1-bot/commit/0e099ba1fa90ac64e4b2435dd09f772e51a8c336))

## [3.5.0](https://github.com/wthueb/wi1-bot/compare/v3.4.0...v3.5.0) (2026-07-06)


### Features

* add log line for remaining transcode queue count ([131bb05](https://github.com/wthueb/wi1-bot/commit/131bb05a7bc074cd6b319ea58a45a5fc4a0fe92a))
* push downloads to 4k instances ([8081a56](https://github.com/wthueb/wi1-bot/commit/8081a568cd0d5947207100c9bdf9e3522c9835f1))

## [3.4.0](https://github.com/wthueb/wi1-bot/compare/v3.3.0...v3.4.0) (2026-06-18)


### Features

* allow quota users to be grouped ([70a864a](https://github.com/wthueb/wi1-bot/commit/70a864a395533fc6fbc1af765e30e91dad151479))

## [3.3.0](https://github.com/wthueb/wi1-bot/compare/v3.2.0...v3.3.0) (2026-05-16)


### Features

* remove pushover download notifications ([a4a99c2](https://github.com/wthueb/wi1-bot/commit/a4a99c29fe26d668a59f7780eb63ea36f17a401b))
