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
A k-distance plot and an eps grid. The number of clusters is stable between 50 and 100 m (24 clusters), so 75 m sits in a plateau; at 150 to 200 m clusters begin to split. min_samples = 3 means at least three reports to call something a hotspot.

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
Compare rankings with expert or authority judgements and with outcomes (does a Critical place reappear?). I did the second as an experiment: the score predicts recurrence only modestly (test ROC-AUC 0.67 on the reference run, 0.69 over five fresh worlds), which is expected since it measures need for attention, not recurrence.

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
Test ROC-AUC 0.73 to 0.78 on the reference run and 0.75 to 0.77 averaged over five fresh worlds, clearly above chance (0.5) and above the priority score, but only 0.00 to 0.02 above the simple "recent activity" baseline (0.71 and 0.75), which is within the world-to-world noise (sd 0.04 to 0.08).

**29. So the model failed?**
No: it is an honest finding. With ~1,400 noisy examples, a one-line heuristic is hard to beat. The deployment rule requires the model to beat the better baseline by 0.03 AUC; it does not, so the model stays switched off. I added that margin after seeing how much results vary between worlds, and I say so. Reporting this with proper baselines is better practice than showing an unproven prediction.

**30. What is a baseline and why include it?**
A trivial predictor to beat. Without it, an AUC of 0.7 sounds good but may be no better than "places with recent reports get more reports".

**31. Explain ROC-AUC, average precision, Brier score and calibration.**
ROC-AUC: chance that a random positive is ranked above a random negative (0.5 = guessing). Average precision: precision averaged over recall, sensitive to the positive rate. Brier: mean squared error of predicted probabilities (lower is better). Calibration: do predicted 60% events happen about 60% of the time?

**32. What does permutation importance show?**
How much test AUC drops when one feature is shuffled; a large drop means the model relies on it.

**33. What would you do with real data?**
Collect more weeks, retrain with the same script (it refuses if there is too little data), check calibration, and keep the deployment gate.

**34. Why is the model switched off when it fails the baselines?**
Showing a number that is no better than a simple count (within noise) adds false precision and risks misleading decision-makers.

## F. Engineering
**35. Why SQLite and Streamlit?**
Free, lightweight and enough for a pilot: one file database, no server, fast development. Limits: single-writer, ephemeral disk on some hosts, not city scale.

**36. Why a services layer and repositories?**
UI pages hold no SQL or ML, so rules are testable and the code is easier to change.

**37. How do you prevent SQL injection and XSS?**
Only parameterised queries; user text is HTML-escaped in map popups and shown with `st.text`.

**38. How are users authenticated?**
Username and password with PBKDF2-HMAC-SHA256 (200,000 iterations, per-user salt), constant-time comparison, a dummy hash even for unknown users, generic error messages, and a database-stored lockout (5 failures, 15 minutes). Details in the next section.

**39. How did you test?**
120+ automated tests across database, privacy, images, rules, clustering, scoring, the ML pipeline and UI smoke tests, plus manual runs on a live server.

**40. What are the main limitations?**
Synthetic-only results, expert weights, reporting bias, session-based anonymity, platform-only "resolved", SQLite scale.

**41. What would you do next?**
Run a real pilot, normalise by area, calibrate thresholds with authority feedback, add a photo severity check and persistent hosting.

## G. Tricky "gotcha" questions
**"Your model is not clearly better than a baseline. Why present it?"** Because the evaluation is the contribution: I show the method, the leakage controls and an honest, nuanced result.
**"Can I trust the 100% DBSCAN recovery?"** It is on synthetic data with well-separated sites; it validates the code and parameter choice, not real-world performance.
**"Could you have tuned until the model won?"** Yes, which is why selection uses cross-validation on train, the test is used once, I stopped tuning when it didn't help, and I added a fresh-seed check. I also admit that some test scores were seen before later changes, so the fresh-seed check is the cleaner evidence.
**"Is a high score proof a place is dirty?"** No. It is evidence from community reports, which are biased and unverified until moderated.

## H. Authentication and authorisation
**42. What is the difference between authentication and authorisation?**
Authentication proves who you are (username and password). Authorisation decides what you may do once known (your role's permissions). They are separate modules: `services/auth.py` and `services/rbac.py`.

**43. How are citizens, government staff and analysts handled separately?**
Each has its own role with its own permissions. Citizens can self-register (optionally) or stay anonymous; analysts, government and administrators are created only by an administrator. Government accounts carry an organisation name that is shown beside their official responses. See the permission matrix in `docs/ACCESS_CONTROL.md`.

**44. Why can't anyone register as government?**
Because anyone could claim to be the municipality. Staff accounts are created by an administrator, start with a temporary password that must be changed, and every official response needs a reference.

**45. Why can't staff report or vote?**
Separation of duties: community evidence and institutional action must not mix. A staff member who wants to report uses a guest session or a citizen account.

**46. Can the administrator record that the authority acted?**
No. Only government accounts can record acknowledged, action reported or cleared. The administrator can record only "forwarded", which they really did. So an admin cannot fabricate official action. This is enforced in the service layer and tested.

**47. Where do you enforce permissions: the UI or the backend?**
Both, but the backend is the real control. Navigation hides pages and pages have guards, yet every sensitive service function calls `require(actor, permission)`, so a missing UI check cannot grant access.

**48. How do you handle forgotten passwords without email?**
Citizens get a one-time recovery code at sign-up (stored only as a hash); using it resets the password and issues a new code. Staff ask an administrator, who issues a temporary password that must be changed.

**49. How do you stop password guessing?**
Slow hashing, per-account lockout stored in the database (5 failures, 15 minutes), generic errors, and an audit log. I found and fixed a bug here: the failure counter was rolled back together with the transaction when the error was raised, so lockout never triggered. A unit test caught it.

**50. What is in the audit log, and why?**
Sign-ins, failures, lockouts, password changes, account changes, moderation, official responses, analytics runs, model training and exports. It supports accountability: who did what and when.

**51. What are the limits of your authentication?**
Sessions are per browser tab, so a refresh signs you out; there is no multi-factor authentication or email verification. For production I would put the app behind OIDC single sign-on and add MFA.

**52. How does address search work and what about privacy?**
The typed address goes to OpenStreetMap's Nominatim service, restricted to the pilot area, rate-limited to one request per second and cached. Only coordinates and a short place name are stored. The page tells users that the text is sent to that service. It needs internet; the map and coordinate options still work offline.
