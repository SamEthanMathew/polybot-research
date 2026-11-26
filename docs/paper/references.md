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
| Rosolia17 | Rosolia, Carvalho, Borrelli. Autonomous Racing using Learning Model Predictive Control. ACC 2017 (arXiv extended version) | arxiv.org/abs/1610.06534 | yes (arXiv page read 2026-11-26; authors corrected, formerly mis-keyed Brown16 "Brown, Borrelli") | LMPC for racing; S2 positioning |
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

## Added 2026-11-09 (literature review 2)

Found by the three sweeps in the log entry "Literature review 2 and re-aim". "yes" means the page was found and the abstract matches; "partial" means search snippets only, so read the paper before citing.

| Key | Reference | Link | Check | Use |
| --- | --- | --- | --- | --- |
| PolyTAS | nickita-khylkouski/polytrack-tas: PolyTrack TAS leaderboard (software, MIT, not peer-reviewed). Records dated to 2026-10-26 | github.com/nickita-khylkouski/polytrack-tas | yes (README and run file read) | **Prior art on our track**: faster verified TAS on all 17 tracks; base laps and fidelity checks for A2 (credit it) |
| Metz21 | Metz, Freeman, Schoenholz, Kachman. Gradients are Not All You Need. 2021 | arxiv.org/abs/2111.05803 | yes | Chaos makes long-horizon gradients unreliable |
| Parmas18 | Parmas, Rasmussen, Peters, Doya. PIPPS: Flexible Model-Based Policy Search Robust to the Curse of Chaos. ICML 2018 | arxiv.org/abs/1902.01240 | yes | "Curse of chaos" |
| Suh22 | Suh, Simchowitz, Zhang, Tedrake. Do Differentiable Simulators Give Better Policy Gradients? ICML 2022 | arxiv.org/abs/2202.00817 | yes (horizon example partial) | Stiffness and discontinuity; zeroth vs first order |
| Xu22 | Xu et al. Accelerated Policy Learning with Parallel Differentiable Simulation (SHAC). ICLR 2022 | arxiv.org/abs/2204.07137 | yes | Short truncated windows against exploding gradients |
| Georgiev24 | Georgiev, Srinivasan, Xu, Heiden, Garg. Adaptive Horizon Actor-Critic. ICML 2024 | arxiv.org/abs/2405.17784 | yes | **Closest prior work** to sensitivity-adapted horizons (gradient-based) |
| Wang23 | Wang, Herbert, Gao. Fractal Landscapes in Policy Optimization. NeurIPS 2023 | arxiv.org/abs/2310.15418 | yes | Lyapunov exponents and non-smooth objectives |
| Krishna23 | Krishna, Brunton, Song. Finite Time Lyapunov Exponent Analysis of MPC and RL. IEEE Access 2023 | arxiv.org/abs/2304.03326 | yes | FTLE analysis of planners |
| Young24 | Young, Pugeault. Enhancing Robustness in Deep RL: A Lyapunov Exponent Approach. NeurIPS 2024 | arxiv.org/abs/2410.10674 | yes | Measures chaos in a physics simulator (for robustness) |
| Krener16 | Krener. Adaptive Horizon Model Predictive Control. 2016 | arxiv.org/abs/1602.08619 | yes | Adaptive-horizon MPC |
| Bohn21 | Bøhn, Gros, Moe. Reinforcement Learning of the Prediction Horizon in MPC. 2021 | arxiv.org/abs/2102.11122 | partial | State-dependent horizon |
| Chung16 | Chung, Pollard. Predictable behavior during contact simulation: a comparison of selected physics engines. CAVW 27, 2016 | ri.cmu.edu/app/uploads/2017/12/ChungCAVW2016.pdf | yes | **Bullet's butterfly effect** |
| Chance22 | Chance et al. On Determinism of Game Engines used for Simulation-based AV Verification. IEEE T-ITS 2022 | arxiv.org/abs/2104.06262 | yes | Determinism per binary |
| Howell22 | Howell et al. Predictive Sampling: Real-time Behaviour Synthesis with MuJoCo. 2022 | arxiv.org/abs/2212.00541 | yes | Simple sampling planner is competitive |
| Ichter18 | Ichter, Harrison, Pavone. Learning Sampling Distributions for Robot Motion Planning. ICRA 2018 | arxiv.org/abs/1709.05448 | yes | Learned proposals |
| Power24 | Power, Berenson. Learning a Generalizable Trajectory Sampling Distribution for MPC. IEEE T-RO 2024 | ieeexplore.ieee.org/document/10449376 | partial | Learned MPPI/iCEM proposals, OOD |
| Kurtz25 | Kurtz, Burdick. Generative Predictive Control. 2025 | arxiv.org/abs/2502.13406 | yes | Bootstrapped proposal for sampling MPC |
| Grill20 | Grill et al. Monte-Carlo Tree Search as Regularized Policy Optimization. ICML 2020 | misovalko.github.io/publications/grill2020monte-carlo.pdf | partial | Prior's effect fades with more simulations |
| Danihelka22 | Danihelka et al. Policy improvement by planning with Gumbel. ICLR 2022 | iclr.cc/virtual/2022/poster/6418 | partial | Priors matter most at few simulations |
| Snell25 | Snell et al. Scaling LLM Test-Time Compute Optimally. ICLR 2025 | arxiv.org/abs/2408.03314 | yes | Guided search wins at low budget, best-of-N at high |
| Lambert20 | Lambert et al. Objective Mismatch in Model-based RL. L4DC 2020 | arxiv.org/abs/2002.04523 | yes | Offline proxy does not track control performance |
| Hansen23b | Hansen et al. MoDem. ICLR 2023 | arxiv.org/abs/2212.05698 | yes | Demonstrations for a planner need care |
| Bagatella22 | Bagatella, Christen, Hilliges. SFP: State-free Priors for Exploration. TMLR 2022 | arxiv.org/abs/2205.13528 | yes | Action-only priors (cf. our state-free result) |
| Wen20 | Wen et al. Fighting Copycat Agents. NeurIPS 2020 | arxiv.org/abs/2010.14876 | yes | Imitators copy previous actions |
| Hay12 | Hay, Russell, Tolpin, Shimony. Selecting Computations: Theory and Applications. UAI 2012 | arxiv.org/abs/1207.5879 | yes | Metareasoning for compute allocation |
| Jones21 | Jones. Scaling Scaling Laws with Board Games. 2021 | arxiv.org/abs/2104.03113 | yes | Train vs test-time compute |
| Fuchs21 | Fuchs et al. Super-Human Performance in Gran Turismo Sport Using Deep RL. RA-L 2021 | arxiv.org/abs/2008.07971 | yes | Superhuman time trial (RL, no search) |
| Heilmeier20 | Heilmeier et al. Vehicle System Dynamics 58(10), 2020 (title and link not confirmed) | not confirmed | no | Minimum-lap-time optimisation |
| Toromanoff19 | Toromanoff, Wirbel, Moutarde. Is Deep RL Really Superhuman on Atari? (SABER). 2019 | arxiv.org/abs/1908.04683 | yes | Human world records as baselines |
| Boldi23 | Boldi, Ding, Spector. Objectives Are All You Need. NeurIPS 2023 ALOE workshop | arxiv.org/abs/2311.02283 | yes | Diversity not needed: closest negative for archives |
| Cuccu11 | Cuccu, Gomez. When Novelty Is Not Enough. EvoApplications 2011, LNCS 6624 | record only (LNCS 6624) | partial | Novelty alone underperforms |
| Gaier19 | Gaier, Asteroth, Mouret. Are QD algorithms better at generating stepping stones than objective-based search? GECCO 2019 Companion | pub.h-brs.de/frontdoor/index/index/year/2019/docId/4545 | partial | The stepping-stone claim we test |

Cautions from this sweep: "beats the human WR" is not a contribution (PolyTAS). Never claim fastest or state of the art. Sensitivity-allocated search is
partly anticipated by Georgiev24 and Krener16; claim only the gradient-free, measured, across-segment version, and only if it passes its tests. Before
submission, search Google Scholar for "Lyapunov" with "MPPI" or "sampling-based MPC".

## Added 2026-11-26 (critique Novelty section)

From `docs/research/critique-2026-11-26.md` (critic 2). "yes" means the arXiv or publisher page was read on 2026-11-26 and
title and authors match; "partial" means search results only; [verify] marks a detail not confirmed.

| Key | Reference | Link | Check | Use |
| --- | --- | --- | --- | --- |
| Machado18 | Machado, Bellemare, Talvitie, Veness, Hausknecht, Bowling. Revisiting the Arcade Learning Environment: Evaluation Protocols and Open Problems for General Agents. JAIR 2018 [verify venue/volume; arXiv page lists none] | arxiv.org/abs/1709.06009 | yes (arXiv page) | Open-loop exploitation of determinism ("Brute"); sticky actions. Horizon positioning |
| Gaina20 | Gaina, Devlin, Lucas, Perez-Liebana. Rolling Horizon Evolutionary Algorithms for General Video Game Playing. 2020 [verify journal: likely IEEE Trans. Games] | arxiv.org/abs/2003.12331 | yes (arXiv page) | RHEA survey; G1/M1 belong to the rolling-horizon family |
| PerezLiebana13 | Perez, Samothrakis, Lucas, Rohlfshagen. Rolling Horizon Evolution versus Tree Search for Navigation in Single-Player Real-Time Games. GECCO 2013, pp. 351–358 | researchr.org/publication/PerezSLR13 | partial (bibliographic record; abstract not read) | First RHEA; G1 positioning |
| Eberhard23 | Eberhard, Hollenstein, Pinneri, Martius. Pink Noise Is All You Need: Colored Noise Exploration in Deep RL. ICLR 2023 (spotlight) | is.mpg.de/en/publications/eberhardetal2023-pinknoise | yes (venue and authors from author page; arXiv ID [verify]) | Coloured-noise objection to pulse proposals |
| Kim22 | Kim, Park, Kwak, Bae, Lee. Smooth Model Predictive Path Integral Control without Smoothing (SMPPI). IEEE RA-L 2022, DOI 10.1109/LRA.2022.3192800 | arxiv.org/abs/2112.09988 | yes (arXiv page) | Contrast: smoothing the control sequence vs structured sampling |
| Sager12 | Sager, Bock, Diehl. The integer approximation error in mixed-integer optimal control. Math. Programming 133(1–2):1–23, 2012, DOI 10.1007/s10107-010-0405-3 | optimization-online.org/2009/02/2224/ | partial (abstract and bibliographic records; full text not read) | Sum-up rounding: binary PWM tracking a relaxed control; pulse positioning |
| ZelikinBorisov94 | Zelikin, Borisov. Theory of Chattering Control with Applications to Astronautics, Robotics, Economics, and Engineering. Birkhäuser, 1994. Fuller's original example: Fuller, 1960 IFAC proceedings, printed 1961 [verify exact Fuller citation] | rd.springer.com/chapter/10.1007/978-1-4757-2135-5_22 | partial (book record; Fuller date from secondary sources) | Fuller phenomenon (chattering); why binary optimal controls may pulse |
| Rosolia18 | Rosolia, Borrelli. Learning Model Predictive Control for Iterative Tasks. A Data-Driven Control Framework. IEEE TAC 2018 [verify venue; arXiv page lists none] | arxiv.org/abs/1609.01387 | yes (arXiv page) | LMPC: sampled safe set and time-to-go; S2 positioning |
| Rosolia20 | Rosolia, Borrelli. Learning How to Autonomously Race a Car: a Predictive Control Approach. [verify venue: likely IEEE TCST 2020] | arxiv.org/abs/1901.08184 | yes (arXiv page; previously [verify] in lit-review-3) | LMPC racing; S2 positioning |
| Stolle06 | Stolle, Atkeson. Policies Based on Trajectory Libraries. ICRA 2006, pp. 3344–3349, DOI 10.1109/ROBOT.2006.1642212 | ri.cmu.edu/publications/policies-based-on-trajectory-libraries | yes (CMU RI record and abstract) | Trajectory libraries; S2 positioning |
| Antonova22 | Antonova, Yang, Jatavallabhula, Bohg. Rethinking Optimization with Differentiable Simulation from a Global Perspective. CoRL 2022 [verify venue; arXiv page lists none] | arxiv.org/abs/2207.00167 | yes (arXiv page) | Rugged landscapes in simulation-based optimisation |
| Gross22 | Groß, Zühlke, Naujoks. Automating Speedrun Routing: Overview and Vision. EvoApplications 2022, LNCS 13224, DOI 10.1007/978-3-031-02462-7_30 | arxiv.org/abs/2106.01182 | yes (arXiv page with journal ref) | Speedrunning as optimisation; TAS context |
| SaiMoen-simplifier | SaiMoen. Explaining Input Simplification (blog, TMInterface AngelScript plugins). 2024 | sai-moen.github.io/TMInterface-AS-SaiMoen/blog/simplifier | yes (page read) | Randomised bruteforce fills inputs with small redundant changes, so TAS pulsing may partly be a search artefact |
| Strogatz15 | Strogatz. Nonlinear Dynamics and Chaos, 2nd ed. Westview Press, 2015 [verify edition, publisher and section: predictability horizon in the Lorenz chapter, §9.3] | (book) | no (not checked; standard textbook) | Lyapunov predictability time T ≈ (1/λ) ln(tol/δ) |
| Boffetta02 | Boffetta, Cencini, Falcioni, Vulpiani. Predictability: a way to characterize complexity. Physics Reports 356:367–474, 2002 | arxiv.org/abs/nlin/0101029 | yes (arXiv page with journal ref) | Predictability time review; horizon positioning |

Also confirmed on 2026-11-26: Pinneri20 (iCEM) is the coloured-noise sampler cited for the pulse comparison (still "partial";
read before citing). Positioning summary (used in draft §2, §4.5, §7.5, §8.1): G1/M1 against RHEA and rolling-horizon
planning; pulse against coloured noise (iCEM, Eberhard23), SMPPI and sum-up rounding; S2 against LMPC and trajectory
libraries; the horizon against Lyapunov predictability time and Machado18.

## Open gaps and cautions

- Chaos limits in optimisation: now covered by Metz21, Parmas18, Suh22, Xu22 and Chung16 (added 2026-11-09). Still none for MPPI in racing.
- Learned proposals for sampling planners are **not new** (Sacks23, Brud25). Our distilled ranker can't be claimed as a novel method. What's new is the measurement setting:
  exact demonstrations, exact verification, and the state-free control.
- No paper found that tests whether demonstrations help a sample-based planner, so the SFT negative looks new, but this is a failure to find, not proof of absence.
- Unconfirmed venue labels in `argo-sft-rl.md`: PostBC, LUFFY, SFT Memorizes RL Generalizes, Q-chunking, BREAD.
