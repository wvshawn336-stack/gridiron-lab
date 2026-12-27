# NFL simulator audit, version 10.1.0 (27 Dec 2026)

## Results on the 87 games (Weeks 9-14, 2026)
Per team. The model was fitted on 2010-2025 only and uses only stats from weeks before each game. These games were not used to tune it. Each cell: simulated average (absolute error, % error).
"Reported" is version 5.2, the engine your numbers came from. "Live" is version 10.0, which already had a flat 1.6x penalty multiplier.

| Stat | Real | Reported (5.2) | Live (10.0) | New (10.1) | vs 5.2 | vs 10.0 |
|---|---|---|---|---|---|---|
| Points | 23.26 | 23.25 (-0.02, -0.1%) | 22.36 (-0.90, -3.9%) | 22.40 (-0.86, -3.7%) | worse | same |
| Total yards | 332.12 | 333.20 (+1.08, +0.3%) | 317.56 (-14.56, -4.4%) | 333.77 (+1.65, +0.5%) | same | better |
| Passing yards | 218.47 | 218.31 (-0.17, -0.1%) | 208.78 (-9.69, -4.4%) | 218.84 (+0.37, +0.2%) | same | better |
| Rushing yards | 113.65 | 114.89 (+1.24, +1.1%) | 108.78 (-4.87, -4.3%) | 114.93 (+1.28, +1.1%) | same | better |
| Penalties | 6.33 | 3.83 (-2.50, -39.5%) | 6.33 (+0.00, +0.1%) | 6.49 (+0.16, +2.6%) | better | worse |
| Penalty yards | 49.45 | 26.81 (-22.64, -45.8%) | 44.29 (-5.15, -10.4%) | 49.86 (+0.42, +0.8%) | better | better |
| 4th-down tries | 1.40 | 0.61 (-0.79, -56.3%) | 1.23 (-0.17, -12.4%) | 1.60 (+0.20, +14.2%) | better | worse |
| Punts | 3.72 | 4.90 (+1.18, +31.8%) | 4.68 (+0.96, +25.9%) | 3.91 (+0.19, +5.0%) | better | better |
| Drives | 10.83 | 12.10 (+1.27, +11.7%) | 11.87 (+1.04, +9.6%) | 10.99 (+0.16, +1.4%) | better | better |
| Explosive plays | 5.41 | 6.34 (+0.93, +17.1%) | 5.91 (+0.50, +9.2%) | 5.54 (+0.13, +2.4%) | better | better |
| Plays | 61.76 | 64.24 (+2.48, +4.0%) | 66.33 (+4.57, +7.4%) | 62.01 (+0.24, +0.4%) | better | better |
| First downs | 19.22 | 17.85 (-1.37, -7.2%) | 17.73 (-1.50, -7.8%) | 19.18 (-0.04, -0.2%) | better | better |
| 3rd-down tries | 12.77 | 12.70 (-0.07, -0.6%) | 12.60 (-0.17, -1.3%) | 12.63 (-0.14, -1.1%) | worse | same |
| 3rd downs made | 5.04 | 4.83 (-0.21, -4.2%) | 4.55 (-0.49, -9.7%) | 4.82 (-0.22, -4.4%) | same | better |
| Field goals tried | 2.15 | 2.12 (-0.03, -1.2%) | 1.87 (-0.28, -12.8%) | 1.92 (-0.23, -10.7%) | worse | better |
| Fumbles lost | 0.38 | 0.67 (+0.29, +75.9%) | 0.66 (+0.28, +74.1%) | 0.48 (+0.10, +27.4%) | better | better |
| Interceptions | 0.80 | 0.71 (-0.09, -11.2%) | 0.71 (-0.09, -11.7%) | 0.74 (-0.07, -8.6%) | better | better |
| Sacks | 2.54 | 2.31 (-0.23, -9.2%) | 2.31 (-0.23, -9.2%) | 2.34 (-0.20, -7.8%) | better | better |
| Rushing TD | 0.96 | 0.85 (-0.11, -11.8%) | 0.86 (-0.10, -10.3%) | 0.89 (-0.07, -7.4%) | better | better |
| Passing TD | 1.47 | 1.58 (+0.11, +7.5%) | 1.54 (+0.07, +4.6%) | 1.47 (+0.00, +0.2%) | better | better |

| Version | Engine winners | Simulated winners | Brier | Points miss per team | One-score games |
|---|---|---|---|---|---|
| 5.2 | 69.0% | 69.0% | 0.1923 | 7.70 | 51.7% (real 46.0%) |
| 10.0 | 71.3% | 70.1% | 0.1880 | 7.48 | 52.3% (real 46.0%) |
| 10.1 | 71.3% | 71.3% | 0.1867 | 7.49 | 51.0% (real 46.0%) |

## Other seasons: 624 games, 2023-25 Weeks 5-18
Each season was simulated by a model fitted only on earlier seasons. These seasons were also my checks during development, and three settings were chosen with them in view (how leads shrink, saving the clock before halftime, plays stopped a yard short). So treat this as strong support, not a fully blind test. The blind tests are the 87 games above, which were run several times but never tuned on, and 79 other 2026 games (Weeks 5-8 and 15-16), which were run once: penalties -4%, 4th downs 0%, punts +1%, drives 0%, explosive plays +7%, penalty yards -11%, points and yards within 5%.

| Stat | Real | Live (10.0) | New (10.1) | Result |
|---|---|---|---|---|
| Points | 22.62 | 22.14 (-0.48, -2.1%) | 22.20 (-0.42, -1.9%) | same |
| Total yards | 333.85 | 314.25 (-19.60, -5.9%) | 337.76 (+3.92, +1.2%) | better |
| Passing yards | 217.24 | 204.12 (-13.11, -6.0%) | 217.40 (+0.16, +0.1%) | better |
| Rushing yards | 116.61 | 110.13 (-6.49, -5.6%) | 120.37 (+3.76, +3.2%) | better |
| Penalties | 6.00 | 5.66 (-0.34, -5.6%) | 5.82 (-0.18, -3.0%) | better |
| Penalty yards | 48.44 | 39.62 (-8.82, -18.2%) | 45.83 (-2.61, -5.4%) | better |
| 4th-down tries | 1.52 | 1.24 (-0.29, -18.8%) | 1.47 (-0.05, -3.4%) | better |
| Punts | 3.82 | 4.61 (+0.79, +20.6%) | 4.05 (+0.23, +5.9%) | better |
| Drives | 10.77 | 11.74 (+0.97, +9.0%) | 10.99 (+0.22, +2.0%) | better |
| Explosive plays | 5.58 | 5.82 (+0.25, +4.4%) | 5.80 (+0.23, +4.1%) | same |
| Plays | 62.28 | 65.49 (+3.21, +5.2%) | 62.25 (-0.03, -0.0%) | better |
| First downs | 19.33 | 17.67 (-1.66, -8.6%) | 19.41 (+0.08, +0.4%) | better |
| 3rd-down tries | 12.83 | 12.55 (-0.28, -2.2%) | 12.60 (-0.23, -1.8%) | same |
| 3rd downs made | 5.06 | 4.58 (-0.48, -9.6%) | 4.89 (-0.17, -3.4%) | better |
| Field goals tried | 1.96 | 1.87 (-0.09, -4.8%) | 1.83 (-0.14, -7.1%) | worse |
| Fumbles lost | 0.45 | 0.64 (+0.20, +43.9%) | 0.47 (+0.02, +4.8%) | better |
| Interceptions | 0.74 | 0.72 (-0.03, -3.7%) | 0.74 (-0.00, -0.1%) | better |
| Sacks | 2.45 | 2.41 (-0.03, -1.3%) | 2.46 (+0.01, +0.4%) | better |
| Rushing TD | 0.91 | 0.87 (-0.04, -4.8%) | 0.93 (+0.02, +1.7%) | better |
| Passing TD | 1.48 | 1.50 (+0.01, +0.8%) | 1.44 (-0.04, -2.9%) | worse |

| Version | Engine winners | Simulated winners | Brier | Points miss per team | One-score games |
|---|---|---|---|---|---|
| 10.0 | 68.6% | 68.8% | 0.2079 | 7.19 | 52.7% (real 53.7%) |
| 10.1 | 68.6% | 68.4% | 0.2080 | 7.20 | 51.6% (real 53.7%) |

### Game-to-game variation (same 624 games)
"In range" is how often the real number fell inside the simulation's 10th-90th percentile range; about 80% or a little more is right for whole-number stats.

| Stat | Real spread (SD) | 10.0 spread | 10.1 spread | 10.1 in range | 10.0 avg miss | 10.1 avg miss |
|---|---|---|---|---|---|---|
| Points | 9.92 | 10.30 | 9.79 | 82% | 7.19 | 7.20 |
| Rushing yards | 50.16 | 54.53 | 49.72 | 74% | 38.00 | 38.10 |
| Penalties | 2.69 | 2.69 | 2.45 | 82% | 2.14 | 2.11 |
| Penalty yards | 24.72 | 20.61 | 22.64 | 76% | 19.91 | 19.21 |
| 4th-down tries | 1.36 | 1.14 | 1.26 | 93% | 1.03 | 1.04 |
| Punts | 1.86 | 2.00 | 1.79 | 87% | 1.54 | 1.38 |
| Drives | 1.67 | 2.39 | 1.61 | 87% | 1.56 | 1.30 |
| Explosive plays | 2.55 | 2.80 | 2.47 | 84% | 1.98 | 1.99 |
| Plays | 8.29 | 13.71 | 8.03 | 80% | 7.18 | 6.55 |
| First downs | 4.84 | 5.85 | 4.79 | 83% | 3.78 | 3.58 |
| 3rd-down tries | 2.54 | 3.07 | 2.43 | 83% | 2.02 | 2.01 |
| 3rd downs made | 2.19 | 2.29 | 2.18 | 87% | 1.77 | 1.74 |
| Field goals tried | 1.33 | 1.26 | 1.25 | 90% | 1.04 | 1.04 |
| Fumbles lost | 0.68 | 0.81 | 0.70 | 95% | 0.63 | 0.58 |
| Interceptions | 0.89 | 0.89 | 0.91 | 95% | 0.71 | 0.71 |
| Sacks | 1.79 | 1.72 | 1.74 | 87% | 1.40 | 1.40 |
| Rushing TD | 0.95 | 0.97 | 0.96 | 95% | 0.73 | 0.73 |
| Passing TD | 1.17 | 1.15 | 1.08 | 93% | 0.90 | 0.90 |

## Causes and fixes
All in `index.html`, function `GLsimulate`, unless noted.

| Problem | Cause | Where | Fix |
|---|---|---|---|
| Too few penalties and yards | One generic foul, 5/10/15 yards. Rate too low, later patched with a flat 1.6x. No kicking-game fouls | `play` (penalty block), `sideParams` (`pen`) | Eight foul groups with their own rate by down, real yardage, whether the play is wiped out, and automatic first downs. Pass interference is a spot foul. `playN`, `offFoul`, `defFoul`, `stFouls` |
| Too few 4th-down tries | Hand-set go/kick table with few game situations | `fourth` | Decision model from every 4th down 2010-25: distance, field position, score, time, team strength, playoffs, kicking conditions, coach. `fourthN` |
| Too many punts | Followed from the two rows above plus too many drives and too few conversions near the marker | `fourth`, `puntFrom` | No punt correction. Punts fall because drives and decisions are right. `puntN` uses real field-position results |
| Too many drives | No kneel-downs, short plays on average, possessions counted with 0:00 left, no clock-saving before halftime | `play`, `tick`, `drive`, `kickoffTo` | Real time between snaps by play result, score and clock; team tempo; kneel-downs; timeouts and spikes; a drive counts at its first snap |
| Too many explosive plays | QB scrambles counted as explosive at 10 yards in the sim but 20 in the real numbers; big plays not tied to field position or situation | `play` (run/pass yards) | Scrambles modelled separately; explosive passes and runs have their own situational odds, moved by team and opponent rates |
| Plays per team varied almost twice as much as real | Penalised snaps counted as plays; drives too random | `play` | Fixed by the drive and clock work |
| Leads never shrank | Real teams give back about 12% of a halftime lead | `late` | Response to the score in `situation`, sized to match how real leads changed in 2012-25 |
| 3rd quarter lost up to 40 seconds | Halftime clock carry-over bug | `tick` | Fixed for NFL |
| Fumbles lost about 45-75% too high | Season fumble rate applied to every play type, plus sacks on top | `play` | Separate rates for runs, catches, sacks and scrambles |
| "Real" punts shown as 3.9 | Teams with no punts were skipped instead of counted as 0. The true average is 3.72 | `vsActual` | Fixed |

Not changed: winner and score prediction code (same fingerprint, `bb5fcc97abeb`), team ratings, quarterback, home-field, injury and weather adjustments, history database, college simulations (identical game by game).

## Tested and left out
Receiver separation, yards after catch, missed tackles, deep-throw rate and defensive pressure did not add repeatable information once team and opponent explosive rates were in. Other offensive fouls (illegal use of hands, pass interference and so on) did not repeat by team, so they use the league rate.
Kept because they did repeat: false starts, holding, coverage and special-teams fouls, opponent-drawn fouls, coach 4th-down habits, tempo, scramble rate, explosive runs and passes (own and allowed), referee crew for holding, coverage and roughing.

## Still off
- Field goals tried: 1.9 vs 2.15 real on the 87 games, about 7% low over 2023-25.
- 4th-down tries: 1.6 vs 1.4 on the 87 games. Within 4% over 2023-25 and within 1% on 79 other 2026 games.
- Fumbles lost: 0.48 vs 0.38 on the 87 games, within 5% over 2023-25.
- Penalties: 11% low in 2024, when the league called more than in earlier years.
- Points: 3.7% low on the 87 games, the same as before. The simulator is tied to the score prediction, which was not changed.
- Per-game penalty counts are mostly luck. The model gets the range right, but no model predicts them well.

## Limits of this test
- ESPN could not be reached from where this was run. Pre-game team stats were rebuilt from play-by-play with the same definitions, and the app was tested with those in place of ESPN's feed.
- Injuries, weather and referee crews were not part of the backtest for any version. The referee effect was tested separately.
- Coverage type, blocking grades and win-rate data are paid or unpublished, so they are not used.
- Playoff stakes (seeding, elimination) are not modelled. Playoff games themselves are.

## Data
| Source | Used for | Updates |
|---|---|---|
| nflverse play-by-play, 2010-25 (CC BY 4.0) | `GLS_SIM` in `index.html`, built by `sim_fit.py` | Once a year after the season |
| nflverse play-by-play, this and last season | `data/sim.json`: team, coach and tempo habits by week, built by `build_data.py` | Daily by the existing GitHub job, 10:23 UTC. No new downloads |
| `data/refs.json` (already in the app) | Referee crew effect | Daily, same job |

## Tests
There was no test suite in the repository. `node sim_tests.js index.html data/sim.json` runs the new one (54 checks; 56 when given an older `index.html` as a third argument to compare against). All pass.
