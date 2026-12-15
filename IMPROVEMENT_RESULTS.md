# Hybrid verification and communication results

All 360 original comparison runs completed. Each policy used the same 30 seeds and 200 steps. The transport experiment adds 120 reliable-link missions and 80 restricted-link missions. The tables show means per mission.

| Policy | Planning seconds | Messages | Reading records | Disagreements | Mean entropy | Sampled spaces (hybrids only) |
|---|---:|---:|---:|---:|---:|---:|
| always | 0.0490 | 400.0000 | 400.0000 | 0.0000 | 2.0690 | — |
| never | 0.5886 | 0.0000 | 0.0000 | 169.1333 | 2.4325 | — |
| exact_selective | 0.5948 | 396.2000 | 396.2000 | 0.0000 | 2.0428 | — |
| exact_sync | 0.2694 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| relaxed_sync | 0.5003 | 314.3667 | 393.5333 | 0.0000 | 2.0554 | — |
| simp_sync | 0.2948 | 314.3667 | 393.5333 | 0.0000 | 2.0554 | — |
| pac_sync | 0.7984 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| sprt_sync | 0.9398 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| risk_sync | 0.2489 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| riskcount_sync | 0.2403 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| hybridpac_sync | 0.2465 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | 0.0 |
| hybridsprt_sync | 0.2377 | 370.0000 | 399.0000 | 0.0000 | 2.0456 | 0.0 |
| exact_bundle | 0.2404 | 185.0000 | 399.0000 | 0.0000 | 2.0456 | — |
| simp_bundle | 0.2591 | 160.9333 | 393.5333 | 0.0000 | 2.0554 | — |
| hybridpac_bundle | 0.2061 | 185.0000 | 399.0000 | 0.0000 | 2.0456 | 0.0 |
| hybridsprt_bundle | 0.2068 | 185.0000 | 399.0000 | 0.0000 | 2.0456 | 0.0 |
| exact_sync_blocked | 0.2446 | 351.6000 | 398.2000 | 6.7000 | 2.0459 | — |
| exact_bundle_blocked | 0.2579 | 175.8000 | 398.2000 | 6.7000 | 2.0459 | — |
| simp_sync_blocked | 0.2440 | 293.6000 | 396.6000 | 7.6000 | 2.0635 | — |
| simp_bundle_blocked | 0.2517 | 150.4000 | 396.6000 | 7.6000 | 2.0635 | — |
| hybridpac_sync_blocked | 0.2197 | 351.2000 | 398.2000 | 6.7000 | 2.0459 | 0.0 |
| hybridpac_bundle_blocked | 0.2131 | 175.6000 | 398.2000 | 6.7000 | 2.0459 | 0.0 |
| hybridsprt_sync_blocked | 0.2119 | 351.2000 | 398.2000 | 6.7000 | 2.0459 | 0.0 |
| hybridsprt_bundle_blocked | 0.2121 | 175.6000 | 398.2000 | 6.7000 | 2.0459 | 0.0 |

## Why the time fell

- pac_sync to hybridpac_sync saved 0.552 s on average per mission (paired 95% interval 0.433 to 0.670 s). The reduction in mean time was 69.1%.
- sprt_sync to hybridsprt_sync saved 0.702 s on average per mission (paired 95% interval 0.608 to 0.796 s). The reduction in mean time was 74.7%.

On 5564 of 6,000 steps each robot had only one or two missing readings. Both hybrids always used exact inference. They use the same exact rule in this setting, so their small timing difference does not establish a winner.

## Why packets fell

The first sender includes its pending readings in the request. A peer that has already sent its readings does not send them twice. Both methods assume reliable synchronized windows outside blackouts. This preserves the reading payload and removes separate requests. The simulator checked the selected actions, reading counts, data packet counts, disagreements and entropy at every paired step. Packet counts do not measure bytes or radio latency. SIMP also benefits and still uses fewer packets.

## Longer histories

Median milliseconds per local check over eight cases. The constructed cases deliberately place all readings on possible destinations.

| History | Gap | Compressed exact | Original PAC | Original SPRT | Hybrid PAC | Hybrid SPRT | Hybrid PAC sampled calls |
|---|---:|---:|---:|---:|---:|---:|
| walk | 4 | 0.651 | 0.712 | 0.735 | 0.660 | 0.572 | 0/8 |
| walk | 8 | 0.759 | 0.878 | 0.960 | 0.690 | 0.686 | 0/8 |
| walk | 16 | 1.145 | 1.240 | 1.147 | 0.876 | 0.737 | 0/8 |
| walk | 32 | 1.928 | 1.665 | 1.632 | 1.365 | 1.326 | 5/8 |
| relevant | 8 | 1.974 | 0.947 | 0.821 | 1.208 | 1.158 | 8/8 |
| relevant | 16 | 6.143 | 1.240 | 1.113 | 1.353 | 1.385 | 8/8 |
| relevant | 24 | 40.494 | 1.563 | 1.440 | 1.622 | 1.739 | 8/8 |

The constructed 24-reading cases all rejected. Sampling was much faster than compressed exact verification there. The original samplers were slightly faster still. These timings describe rejection-heavy local checks.

## Statistical audit

- Cutoff 0 had 0 incorrect acceptances in 2400 checks. 2400 checks used sampling.
- Cutoff 64 had 0 incorrect acceptances in 2400 checks. 0 checks used sampling.

These repeated checks use 12 fixed cases. The audit does not establish a mission-wide bound. The exact branch uses a 5% violation threshold. The supplied model assumes independent static cells and one-step planning. See [methods](IMPROVED_METHODS.md) for derivation and reproduction commands.
