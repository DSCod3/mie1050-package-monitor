# Monday session results


Every number below comes from tools/analyze_monday.py. Tables are in this folder.


**Repeatability (REP_1, one operator).** drop20 freefall_s: 0.174 +/- 0.013 (CV 8%, n 9) | drop20 peak_g: 5.31 +/- 2.3 (CV 44%, n 9) | tipside tilt_max_deg: 90.1 +/- 4.7 (CV 5%, n 11) | open light_rise: 1.44e+03 +/- 3.9 (CV 0%, n 10) | drop20 height_cm (g t^2/2): 15 +/- 2.2 (CV 15%, n 9). Correct class: rules 100%, model 100% of 30 events.

**Demo run repeated (40 steps).** Hand rules right on 28, extra model on 34. Per step in repdemo_steps.csv.

**Sensitivity, lid closed (SENS_1).** knock: applied 10 times, 10 events detected, 0 rule alerts | bright lights: applied 5 times, 0 events detected, 0 rule alerts | bright flash: applied 5 times, 0 events detected, 0 rule alerts.
