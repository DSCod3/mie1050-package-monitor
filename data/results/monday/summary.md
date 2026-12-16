# Monday session results


Every number below comes from tools/analyze_monday.py. Tables are in this folder.


**Sample timing.** 14 recordings, 1,148,888 samples, 191 min. Mean period 10000.0 us (rate 100.00 Hz), worst 10,006 us, 0 late rows (period over 15 ms).

**Accelerometer (six faces).** x: offset +1 mg, scale 0.982 (-1.8%), y: offset -32 mg, scale 1.007 (+0.7%), z: offset +4 mg, scale 1.020 (+2.0%). Rest noise 3.7 mg (SD per axis, mean of the faces). Magnitude at rest 0.976 to 1.040 g before correction.

**Ultrasonic in the bay.** 5 distances, 175 readings. Error against the tape -3.1 to +0.0 mm (mean absolute 1.0 mm), spread (SD) up to 4.6 mm. Fit: reading = 1.000 x tape -1.0 mm.

**Light sensor.** 4 open-box levels from 9 to 1700 lux read 292 to 1532 counts. Counts rise by 587 per tenfold increase in light (R^2 0.891, approximate because the phone meter is not a calibrated instrument). Lid closed: SENS_1 (lit room, lights switched and flashlight on the lid, 6.2 min): 1 to 2 counts | REL_still (2 h untouched, 120 min): 1 to 2 counts.

**BME680 against the reference (7 readings, reference 6.5 to 24.4 C).** Temperature: BME680 minus reference +4.69 C (range +4.24 to +5.19). Humidity: -5.5 points (range -12.4 to -2.3). indoor (5): +4.69 C, -4.8 RH points | outdoor (2): +4.71 C, -7.4 RH points. Fit: BME680 = 0.999 x reference +4.72 C. After subtracting the mean offset the readings scatter by 0.36 C (SD). 0 of 7 readings were taken while the board was still changing by 0.1 C per minute or more. If the reference air is warmed to the BME680's own temperature (same water content, Magnus formula), the humidity difference becomes +3.9 points (range +1.7 to +10.6). The reference is rated about +/-1 C and +/-2 to 3% RH, so differences inside that are not resolved. A steady positive temperature offset is the board's self-heating, and the warmer air at the sensor also reads drier.

**Repeatability (REP_1, one operator).** drop20 freefall_s: 0.174 +/- 0.013 (CV 8%, n 9) | drop20 peak_g: 5.31 +/- 2.3 (CV 44%, n 9) | tipside tilt_max_deg: 90.1 +/- 4.7 (CV 5%, n 11) | open light_rise: 1.44e+03 +/- 3.9 (CV 0%, n 10) | drop20 height_cm (g t^2/2): 15 +/- 2.2 (CV 15%, n 9). Correct class: rules 100%, model 100% of 30 events.

**Demo run repeated (40 steps).** Hand rules right on 28, extra model on 34. Per step in repdemo_steps.csv.

**Sensitivity, lid closed (SENS_1).** knock: applied 10 times, 10 events detected, 0 rule alerts | bright lights: applied 5 times, 0 events detected, 0 rule alerts | bright flash: applied 5 times, 0 events detected, 0 rule alerts.

**Environment stimuli (SENS_env).** hand: -0.0 C, +0.6 RH points, gas resistance down 4% | breath: +1.5 C, +44.1 RH points, gas resistance down 69% | wipe: +0.2 C, +12.2 RH points, gas resistance down 94%.

**Reliability, untouched box (REL_still).** 120 min: 0 events detected, 0.0 rule alerts per hour, 0.0 model alerts per hour. Sample rate 100.00 Hz with 0 late rows in 719996 samples. Resting acceleration 1.024 g with 2.9 mg noise (SD). Light 1 to 2 counts with the lid closed.

**Start-up after a USB replug (3 times).** Rate 100.0 to 100.0 Hz, 0 late rows, rest level 1.019 to 1.021 g in the first 2 s.

**Room-light calibration (before and after).** 25 peeks and openings done in 2 rooms, 21 detected as events. Peek or open called right with the fixed 300-count line: 12 of 25. With each room's own line (geometric mean of one reference peek and one reference opening): 20 of 25. room1 open -: 6 of 6 detected, rise 1380 to 1410 counts | room1 peek away: 3 of 3 detected, rise 165 to 433 counts | room1 peek toward: 3 of 3 detected, rise 1202 to 1317 counts | room2 open -: 5 of 5 detected, rise 859 to 862 counts | room2 peek toward: 4 of 4 detected, rise 616 to 675 counts | room2 peek away: 0 of 4 detected, rise 3 to 11 counts.

**Lid clips (before and after), same floor and height.** clips off: 2 of 11 drops let light in (rise of 25 counts or more), 2 reached the OPEN level, impacts 5.69 g (SD 1.36) | clips on: 0 of 11 drops let light in (rise of 25 counts or more), 0 reached the OPEN level, impacts 6.12 g (SD 2.32).
