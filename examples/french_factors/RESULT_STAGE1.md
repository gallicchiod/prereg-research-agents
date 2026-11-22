# Stage 1 result (aggregates only)

> This is a worked example of a method. It is not investment advice, it is not a recommendation to buy, hold or sell any fund, and it decides nothing about anybody's savings.

- plan seal sha256: 660f869c3a28a0792adceacf49e318af9043ab88aecf90a6366f5cf10564dcec
- note 1 seal sha256: 0a75cc1d5c6322a431f2621aea5bafdb8a9589b277b0888f610ac848d9a92ce5
- fee book sha256: d711f789bc0994f6a9909dec5253b4f6b0cd254ccb8e1db696e453481a3dd181
- monthly drag per factor, bps: HML=1, RMW=1, UMD=1
- data (downloaded 2026-11-22T08:12:28Z): F-F_Research_Data_Factors_CSV.zip sha256=b03d39e4bb253dda0f14893db3b78e64b40b8d6549a0fc0fd4111dae84c98618; F-F_Research_Data_5_Factors_2x3_CSV.zip sha256=17d7a575e71d6764a70ddec3f8d887756c0eebf3a60f64d6ba95d2adde3fed26; F-F_Momentum_Factor_CSV.zip sha256=27ed60e5b2caa9ea334a261cddfa864a9926f6bf45e9677c95dfd835c5abb315
- toolkit version: 0.1.0

Erratum: `ERRATUM_2026-11-22_C2_UMD.md` (sha256 66cd0cdbb08b349926722de3f65f7d2b66f3219672fce09960888824b620dd96); amendment: `note_1.md`, which replaces the sign-flip null by a block bootstrap-t.

Outcome by the note's rule: **INVALID (method reason): a canary failed under note 1; the example closes**

No power figure was computed: a canary failed first (note 1 Sec. 6).

| canary | HML | RMW | UMD |
|---|---|---|---|
| C2 size: reject rate / limit / pass | 0.0170 / 0.0224 / True | 0.0255 / 0.0224 / False | 0.0440 / 0.0224 / False |
| C3 planted: power / limit / pass | 1.0000 / 0.99 / True | 0.9890 / 0.99 / False | 0.9550 / 0.99 / False |

C1 (loader poison): calibration_returns_exactly_the_calibration_rows=True, nothing_after_200412_converted=True, test_mode_without_gate_raises=True

Maximum YYYYMM converted to numbers in this run: 200412. Holdout read: no. Test window loaded: no.
Wall-clock runtime of stage 1: 77 s with 14 worker processes on a machine with 14 cores.
Gate file sha256: None.
