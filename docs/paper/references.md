# Verified references (2026-11-05)

Checked on the web. "Partial" means confirmed from search results, abstract not read: read before citing. Venues missing here were not confirmed. Do not add a
reference to the paper without checking it this way.

| Key | Reference | Link | Check | Use |
| --- | --- | --- | --- | --- |
| Limozin26 | Limozin, Durech, Hoefler, Schlag, Pyatkin. SFT-then-RL Outperforms Mixed-Policy Methods for LLM Reasoning. 2026 | arxiv.org/abs/2604.23747 | yes | Baseline-care motivation: two baseline bugs reversed a result |
| Anthony17 | Anthony, Tian, Barber. Thinking Fast and Slow with Deep Learning and Tree Search. NeurIPS 2017 | arxiv.org/abs/1705.08439 | yes | Expert iteration |
| Silver17 | Silver et al. Mastering Chess and Shogi by Self-Play with a General RL Algorithm. 2017 | arxiv.org/abs/1712.01815 | yes (authors not checked) | AlphaZero |
| Hubert21 | Hubert et al. Learning and Planning in Complex Action Spaces. ICML 2021 | arxiv.org/abs/2104.06303 | yes | Sampled search |
| Wang25 | Wang et al. Bootstrapped Model Predictive Control. ICLR 2025 | arxiv.org/abs/2503.18871 | yes | Policy mimics planner |
| Liu26 | Liu, Ye, Du, Xie. Iterative Gumbel Planning for Continuous Control. 2026 | arxiv.org/abs/2611.02236 | yes | Distilling search into a proposer |
| Sacks23 | Sacks, Boots. Learning Sampling Distributions for MPC. PMLR 205, 2023 | arxiv.org/abs/2212.02587 | partial | **Closest prior work** on learned proposals |
| Brud25 | Brudermüller et al. Generative Models From and For Sampling-Based MPC. 2025 | arxiv.org/abs/2510.14643 | yes | **Closest prior work**: distils the sampler into a proposer |
| Williams17 | Williams et al. Information Theoretic MPC for Model-Based RL. ICRA 2017 | homes.cs.washington.edu/~bboots/files/InformationTheoreticMPC.pdf | partial | MPPI |
| Pinneri20 | Pinneri et al. Sample-efficient Cross-Entropy Method for Real-time Planning. CoRL 2020 | arxiv.org/abs/2008.06389 | partial | CEM planning |
| Lowrey18 | Lowrey et al. Plan Online, Learn Offline. | arxiv.org/abs/1811.01848 | partial | Planning with a learned value |
| Hansen23 | Hansen, Su, Wang. TD-MPC2. 2023 | arxiv.org/abs/2310.16828 | yes | MPC with learned value (component C) |
| Liniger14 | Liniger, Domahidi, Morari. Optimization-Based Autonomous Racing of 1:43 Scale RC Cars | arxiv.org/abs/1711.07300 | yes | Receding-horizon racing |
| Brown16 | Brown, Borrelli. Autonomous Racing using Learning MPC | arxiv.org/abs/1610.06534 | partial | Lap-time MPC |
| Jain25 | Jain et al. A Smooth Sea Never Made a Skilled SAILOR. 2025 | arxiv.org/abs/2506.05294 | yes | Imitation plus search beats BC |
| Mhammedi26 | Mhammedi, Cohan. Uncertainty Guided Tree Search. 2026 | arxiv.org/abs/2603.22273 | yes | Explore by search, then distil |
| Ecoffet21 | Ecoffet et al. First return, then explore. Nature 2021 | arxiv.org/abs/2004.12919 | yes | Archive of states |
| Mouret15 | Mouret, Clune. Illuminating search spaces by mapping elites. 2015 | arxiv.org/abs/1504.04909 | yes | MAP-Elites |
| Lu25 | Lu, Hu, Clune. Intelligent Go-Explore. ICLR 2025 | arxiv.org/abs/2405.15143 | yes | Learned cell selection |
| Salimans18 | Salimans, Chen. Learning Montezuma's Revenge from a Single Demonstration | arxiv.org/abs/1812.03381 | yes | Starting from a demonstration |
| Bhatt26 | Bhatt, Chou, Atanasov. Rainbow-DemoRL. ICRA 2026 | arxiv.org/abs/2603.27400 | yes | Demonstrations in online RL |
| Wagenmaker25 | Wagenmaker et al. Posterior Behavioral Cloning. 2025 | arxiv.org/abs/2512.16911 | yes | Broad pretrained prior |
| Weaver24 | Weaver et al. BeTAIL. 2024 | arxiv.org/abs/2402.14194 | yes | Racing demonstrations plus online learning |
| Wurman22 | Wurman et al. Outracing champion Gran Turismo drivers with deep RL. Nature 2022 | nature.com/articles/s41586-021-04357-7 | yes | GT Sophy; cite this, not the blog |
| Murphy13 | Murphy. The First Level of Super Mario Bros. is Easy with Lexicographic Orderings and Time Travel. SIGBOVIK 2013 | cs.cmu.edu/~tom7/mario/mario.pdf | partial | Earliest demonstrations-plus-search TAS precedent |
| SBench26 | Fujinuma et al. SpeedrunBench. 2026 | arxiv.org/abs/2610.08076 | yes | Speedrunning as a benchmark (LLM agents) |
| Blonigan | Multiple Shooting Shadowing for sensitivity analysis of chaotic systems | arxiv.org/abs/1704.02047 | partial | Divergence under chaos |
| Schoukens19 | On the smoothness of nonlinear system identification | arxiv.org/abs/1905.00820 | partial | Single vs multiple shooting on chaotic systems |
| Linesight | Linesight documentation (software, not a paper) | linesight-rl.github.io/linesight/build/html | yes; do not claim IQN from these docs | Trackmania RL |
| DeltaZero | cheatoskar/DeltaZero (software, no paper) | github.com/cheatoskar/DeltaZero | repo only | Trackmania BC plus PPO |
| SaiMoen | TMInterface bruteforce intuition (blog) | sai-moen.github.io/TMInterface-AS-SaiMoen/blog/bf_intuition/ | yes; no official manual found | Baseline |

## Open gaps and cautions

- No direct reference found for chaos limits in trajectory optimisation for control, or for MPPI in racing.
- Learned proposals for sampling planners are **not new** (Sacks23, Brud25). Our distilled ranker can't be claimed as a novel method. What's new is the measurement setting:
  exact demonstrations, exact verification, and the state-free control.
- No paper found that tests whether demonstrations help a sample-based planner, so the SFT negative looks new, but this is a failure to find, not proof of absence.
- Unconfirmed venue labels in `argo-sft-rl.md`: PostBC, LUFFY, SFT Memorizes RL Generalizes, Q-chunking, BREAD.
