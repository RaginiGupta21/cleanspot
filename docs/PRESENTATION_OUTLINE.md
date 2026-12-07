# Presentation outline (12 slides, about 10 minutes)

1. **Title:** CleanSpot, community cleanliness intelligence. Name, course, guide.
2. **Problem:** scattered complaints, no ranking, silence mistaken for action. One striking photo or stat from your pilot area.
3. **Objectives:** the five objectives from the report.
4. **Solution overview:** screenshot of Report page and Map. Flow: report → cluster → score → rank.
5. **Architecture:** the layer diagram (UI, services, repositories, SQLite, analytics). Say "pages have no SQL or ML".
6. **Data:** pilot plan, quality controls, synthetic generator and why it is flagged. State plainly which results are synthetic.
7. **Hotspots:** DBSCAN with haversine; k-distance plot; eps plateau table; 100% planted-hotspot recovery; the silhouette caveat.
8. **Priority score:** the formula, the worked example (73.7, High), confidence capping, sensitivity analysis.
9. **ML model:** task and label, snapshots, time split with gap, baselines. Show the leakage diagram.
10. **Results:** the model comparison table and ROC plot. Message: above chance, **not above the simple baseline**, so the app switches it off. Show you can report a negative result.
11. **Honesty and privacy:** authority-response separation, EXIF stripping, anonymity, bias statement. Limitations slide content.
12. **Conclusion and next steps:** pilot, normalisation, calibration, hosting. Live demo or backup screenshots.

**Demo script (3 minutes):** Report an issue (map click, photo) → Issue tracker (see "No authority response recorded", vote) → Admin (verify, recompute) → Priority rankings (open one explanation) → Analytics > Model training.
**Backup:** take screenshots in advance; keep the demo on the seeded dataset in case Wi-Fi fails.
