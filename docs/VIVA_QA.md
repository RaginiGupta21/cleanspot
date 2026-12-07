# Viva preparation: questions and model answers

Short answers you can say aloud, then the detail behind them. Learn the *reasons*, not the wording.

## A. The project
**1. In one minute, what is CleanSpot?**
A web app where residents report garbage problems with a photo, severity and map location. It clusters reports into hotspots, scores each hotspot with a transparent formula, and ranks locations Critical to Low so attention goes where evidence is strongest. It never claims an authority has acted.

**2. Why this problem?**
Complaints are scattered, nobody sees which places matter most, and silence is often misread as action. A data-driven, auditable ranking plus honest status handling addresses both.

**3. Who uses it?**
Residents (report, confirm), moderators (verify, log authority responses), analysts or authorities (read rankings).

**4. What is novel or careful about it?**
The separation of community status from authority action, the explainable score with confidence capping, privacy by design, and an honestly evaluated ML component that is switched off when it doesn't beat baselines.

## B. Data
**5. Where did the data come from?**
Currently a synthetic generator that I wrote, flagged `is_synthetic=1` and excluded from real analytics by default. The plan is a 2-week pilot with classmates, plus optional public complaint records loaded via the importer.

**6. Why synthetic data? Isn't that cheating?**
Not if it is labelled and used correctly. It lets me test code, and because I know the planted hotspots I can *validate* DBSCAN (100% recovery). It can't prove real-world accuracy, and I say so.

**7. How realistic is it?**
It models chronic, emerging, fading and sporadic sites, clean-ups that reset piles, severity growing with neglect, weekend and rush-hour peaks, a few prolific reporters and uneven area reporting. It is still a simulation of my assumptions.

**8. How do you control data quality?**
Bounding box, rate limits, duplicate and photo-reuse checks, moderation queue, and a data-quality panel (reporter concentration, photo share, verification share, window length).

**9. What about bias?**
Active areas report more, so few reports does not mean clean. The Methodology page and analytics say this explicitly. A future fix is normalising by area.

**10. Privacy?**
No accounts; session token stored only as a salted HMAC; photo EXIF/GPS stripped; coordinates rounded to ~11 m in public views; emails and phone numbers masked; reporter hashes never exported.

## C. Clustering
**11. Why DBSCAN and not KMeans?**
I don't know the number of hotspots, they have irregular shapes, and many reports are strays. DBSCAN needs no k and labels strays as noise. KMeans forces every point into a cluster.

**12. Why the haversine metric?**
Latitude/longitude are angles on a sphere; Euclidean distance on degrees is distorted. Haversine gives true metres.

**13. How did you choose eps = 75 m and min_samples = 3?**
A k-distance plot and an eps grid. The number of clusters is stable between 30 and 100 m (24 clusters), so 75 m sits in a plateau; at 200 m clusters begin to split. min_samples = 3 means at least three reports to call something a hotspot.

**14. Silhouette was 0.95. Isn't that suspiciously good?**
Yes, and I flag it. The synthetic sites are tight and ≥ 300 m apart. Real data will give lower values; I'd treat 0.95 as a property of the simulation.

**15. What happens to isolated reports?**
They are noise for clustering but still ranked individually as "isolated" locations.

## D. Priority score
**16. Explain the formula.**
Score = 100 × (0.35 severity + 0.25 frequency + 0.20 recency + 0.20 feedback), each part scaled 0 to 1 and shown to the user. (Worked example: 29.2 + 20.3 + 12.2 + 12.0 = 73.7, High.)

**17. Why those weights?**
Expert judgement: severity matters most for health risk, then how many people see it, then freshness, then community confirmation. They are *not* learned, and I test sensitivity by shifting each ±10 points and measuring rank stability (Spearman, top-5 overlap).

**18. Why log for frequency?**
To damp spam and diminishing returns: the 10th report adds less information than the 2nd.

**19. Why exponential decay with a 7-day half-life?**
A report loses half its weight each week, which rewards fresh evidence smoothly instead of a hard cut-off.

**20. What stops one person gaming the ranking?**
Daily rate limit, same-reporter duplicate block, log-damped frequency, voting on your own report blocked, and confidence capping: a location with little independent evidence can't be Critical.

**21. What does "confidence" mean?**
How much independent evidence backs the score (distinct reporters, moderator verification), not how bad the place is.

**22. How do you avoid implying authorities acted?**
Authority responses are a separate table that only an admin can fill, with a mandatory reference. No row means the UI says "No authority response recorded". "Resolved by community" is labelled as such, and explanations never use action language (there is a test for it).

**23. How would you validate the score against reality?**
Compare rankings with expert or authority judgements and with outcomes (does a Critical place reappear?). I did the second as an experiment: the score predicts recurrence only modestly (test ROC-AUC 0.56 on the demo run, ≈0.69 over five seeds), which is expected since it measures need for attention, not recurrence.

## E. The machine-learning model
**24. What is the model's task and label?**
Predict whether a new report appears near an established hotspot within 7 days. The label is what actually happened next, so no manual labelling is needed.

**25. How did you avoid data leakage?**
At each snapshot date I cluster and compute features using only reports up to that date; the label uses the following 7 days; train/test are split by time with a 7-day gap; there is a unit test proving features ignore the future.

**26. Why not a random train/test split?**
The same hotspot appears in many rows; a random split lets the model learn its future from neighbouring snapshots and gives inflated scores.

**27. Which models, and how did you choose?**
Regularised logistic regression, random forest and gradient boosting, chosen by 3-fold expanding-window cross-validation on the training period only. The test period is used once.

**28. What were the results?**
Test ROC-AUC 0.64 to 0.67 (default run) and ≈0.71 to 0.73 over five fresh seeds, above chance (0.5) but **not above** the simple "recent activity" baseline (0.68 and 0.76).

**29. So the model failed?**
No: it is an honest finding. With ~1,400 noisy examples, a one-feature heuristic is hard to beat. The system is built to detect that and to leave the model switched off. Reporting a negative result with proper baselines is better practice than showing an unproven prediction.

**30. What is a baseline and why include it?**
A trivial predictor to beat. Without it, an AUC of 0.7 sounds good but may be no better than "places with recent reports get more reports".

**31. Explain ROC-AUC, average precision, Brier score and calibration.**
ROC-AUC: chance that a random positive is ranked above a random negative (0.5 = guessing). Average precision: precision averaged over recall, sensitive to the positive rate. Brier: mean squared error of predicted probabilities (lower is better). Calibration: do predicted 60% events happen about 60% of the time?

**32. What does permutation importance show?**
How much test AUC drops when one feature is shuffled; a large drop means the model relies on it.

**33. What would you do with real data?**
Collect more weeks, retrain with the same script (it refuses if there is too little data), check calibration, and keep the deployment gate.

**34. Why is the model switched off when it fails the baselines?**
Showing a number that is no better than a simple count adds false precision and risks misleading decision-makers.

## F. Engineering
**35. Why SQLite and Streamlit?**
Free, lightweight and enough for a pilot: one file database, no server, fast development. Limits: single-writer, ephemeral disk on some hosts, not city scale.

**36. Why a services layer and repositories?**
UI pages hold no SQL or ML, so rules are testable and the code is easier to change.

**37. How do you prevent SQL injection and XSS?**
Only parameterised queries; user text is HTML-escaped in map popups and shown with `st.text`.

**38. How are admins authenticated?**
PBKDF2-HMAC-SHA256 with a per-user salt and 200,000 iterations, constant-time comparison, a hash even for unknown users, and a login lockout after 5 failures.

**39. How did you test?**
90 automated tests across database, privacy, images, rules, clustering, scoring, the ML pipeline and UI smoke tests, plus manual runs on a live server.

**40. What are the main limitations?**
Synthetic-only results, expert weights, reporting bias, session-based anonymity, platform-only "resolved", SQLite scale.

**41. What would you do next?**
Run a real pilot, normalise by area, calibrate thresholds with authority feedback, add a photo severity check and persistent hosting.

## G. Tricky "gotcha" questions
**"Your model is worse than a baseline. Why present it?"** Because the evaluation is the contribution: I show the method, the leakage controls and an honest negative result.
**"Can I trust the 100% DBSCAN recovery?"** It is on synthetic data with well-separated sites; it validates the code and parameter choice, not real-world performance.
**"Could you have tuned until the model won?"** Yes, which is why selection uses cross-validation on train, the test is used once, I stopped tuning when it didn't help, and I added a fresh-seed check.
**"Is a high score proof a place is dirty?"** No. It is evidence from community reports, which are biased and unverified until moderated.
