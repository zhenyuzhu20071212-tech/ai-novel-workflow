# Cross-model scoring calibration

Topic selection is where AI fiction pipelines usually fool themselves: the model that
invented a topic also grades it. This project scores every topic batch with **three
independent scorers** (the orchestrator plus two external models that never see the
orchestrator's scores), on five dimensions, 0–10 each:

- **Mechanism** — does the premise contain a hard rule that generates plot by itself?
- **Immersion （代入感）** — is the protagonist someone the target reader identifies with?
- **Hook** — does the first screen create an unclosed question?
- **Differentiation** — new against the *market*, not against our own inventory.
- **Sustainability** — can it sustain dozens of episodes / a paid second half?

Headline threshold: mechanism ≥ 8 **and** external mean ≥ 40/50. If the two external
scorers differ by ≥ 8 points, the topic is marked controversial and demoted one tier.

## Calibration findings (measured across batches 12–27)

1. **Self-scores run ~5 points hot.** The orchestrator's scores are systematically
   optimistic; all headline and publish-order decisions use the external mean.
2. **Differentiation is judged against the market.** A topic that is new to our
   inventory but saturated in the market scores low. Inventory adjacency only affects
   publish spacing.
3. **Title-spoiler deduction.** If the title gives away the whole payoff, readers come
   only to watch it happen — mechanism points are deducted and publish order demoted.
4. **Mechanism sustainability is the top discriminator.** "Limited uses + a cost per
   use" and "rule + countdown" mechanisms outscore one-shot identity gags and pure
   evidence-list premises. List-style premises must be given a sustaining mechanism in
   the generation contract (e.g., each ledger entry unlocks a new scene).
5. **"Equivalent variables" are judged strictly.** A story without an explicit golden
   finger needs a substitute variable that carries its own loop
   (use → gain → reaction → reuse). Coincidence, mind-reading, or a one-time rule
   reversal does not qualify; external scorers cap such mechanisms at ≤ 6.
6. **Exotic identities tax immersion.** Transmigrated servants, sect elders, and other
   far-from-reader identities get immersion capped around 5–7 externally, whatever the
   orchestrator thinks. Generation contracts counter this with modern-identity anchors.
7. **No-closure premises fail the paywall test.** "Never explain the mystery" endings
   score sustainability ≈ 4: paid short fiction needs the knot cut, not admired.
   Blankness may carry atmosphere, never the main line.
8. **Evidence-chain costs must be paid, not risked.** A mechanism whose "cost" is mere
   danger scores lower than one where each use destroys something real.

## Worked example (batch 27, external means)

| Topic | Orchestrator | External A | External B | External mean | Verdict |
|---|---|---|---|---|---|
| Tea servant flees a massacre to become a courier | 45 | 44 | 41 | 42.5 | Headline |
| Blind-date man's hidden price tag: ¥840,000 | 43 | 39 | 46 | 42.5 | Headline |
| Chief mourner at her fiancé's funeral | 44 | 42 | 39 | 40.5 | Headline |
| Three stools repaired for the sect | 41 | 40 | 28 | 34 | Demoted — coincidence-driven, no loop |
| New-Year AA-bill vs. chore roster | 42 | 41 | 30 | 35.5 | Seasonal reserve — 11-point scorer gap |

The two demotions are the system working as intended: both topics looked strong to
their author and weak to independent readers.
