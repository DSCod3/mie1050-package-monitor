/*
  MIE1050 - Course Project (Protective Packaging and Handling Assessment) - Package Logger
  Group 9 (Camilo Upegui, Dhruv Sharma)

  Purpose
  -------
  Log RAW accelerometer, light and microphone values at a fixed rate while the box is handled,
  so the event detector, the features and the classifier can be designed on the laptop first.
  Nothing is detected or classified here on purpose.

  Built from ride_logger.ino (pattern recognition assignment):
    - same pins, display and I2C initialisation, same micros() scheduler with dt_us in every row
    - the accelerometer is still read FIRST in every period

  Changes made relative to ride_logger.ino:
    - BMA400 range is +/-16 g instead of +/-2 g (a landing saturates anything smaller).
      One step is now about 7.8 mg. Output rate and filter are unchanged (200 Hz, 48 Hz bandwidth).
    - the BME680 is not read (the baseline does not use temperature, humidity or pressure)
    - the ADS1015 (I2C 0, address 0x48) is read every period:
        microphone, channel 0: MIC_BURST readings back to back. The row carries the first reading
                               (mic_raw) and the peak-to-peak of the burst (mic_pp), which is the
                               loudness measure. The burst lasts a few ms, so mic_pp sees sound
                               above a few hundred Hz. It is not a waveform.
        light, channel 2:      one reading every LIGHT_EVERY_N samples (10 Hz)

  CSV header (one row per accelerometer sample):
    time_ms,dt_us,ax_g,ay_g,az_g,light,light_seq,mic_raw,mic_pp
      light      latest light reading in ADC counts, repeated until the next one
      light_seq  counts light readings, so the analysis knows which rows carry a new one
      mic_raw    first microphone reading of the burst, ADC counts
      mic_pp     max - min of the burst, ADC counts

  Slow sensors, added Dec 7 for the live demo (payload and environment states):
    - ultrasonic range (HC-SR04 type, trigger 40, echo 39), one ping every US_EVERY_N samples (5 Hz).
      It looks into the payload bay, so the distance says if the contents are there and if they moved.
      The ping runs AFTER the CSV row is printed and has a short timeout, so it cannot delay a sample.
      The microphone burst is skipped on a ping sample to leave time for it (the mic values repeat).
    - BME680 (I2C 0, 0x76): temperature, humidity, pressure and gas resistance once per second,
      read without blocking (beginReading / endReading), same pattern as ride_logger.ino.
    These do NOT change the CSV row. They go out on their own line, 5 times per second:
      E,time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq
        us_mm    distance in mm (343 m/s), -1 if no echo within US_TIMEOUT_US
        env_seq  counts BME680 readings (0 = none yet, the four values are then 0)
    capture.py saves these lines to <test>_env.csv, live_demo.py uses them for the contents and
    environment tiles. features.py and the tree never see them, so the Dec 5-6 results are unchanged.
    NOT YET RUN ON THE BOARD (written Dec 7 without the board). After flashing: press b once, check
    that there are no OVERTIME lines, and check the E lines look sensible. Keys u and e switch them off.

  Serial keys:
    u   ultrasonic pings on / off
    e   BME680 readings on / off
    b   rate check: times the accelerometer read, one microphone burst, one light read, one row
        print and one display update. RUN THIS ONCE AFTER FLASHING. The sum must stay well under 10 ms.
    l   display updates on / off
    g   cycle the ADC gain (1x, 2x, 4x). Use it if mic_pp barely moves when you clap.
    c   channel scan: for 5 s, reads all four ADS1015 channels as fast as it can and prints the
        min, max and mean of each. Clap, cover the light sensor or tap a new mic during the scan to
        see which channel moves. Logging pauses during the scan.
    m   move the microphone to the next ADS1015 channel (skips the light channel). Use it after
        the scan shows where an external microphone is wired. The choice is not saved on reset.

  Recording rule: seal the box, put it down, keep it still for the first 2 s of every recording.

  Libraries: SparkFun BMA400, Adafruit ADS1X15, Adafruit ST7735 and ST7789, Adafruit GFX.
  Serial baud: 115200.

  Ran on the board Nov 29: 100.0 Hz with 0 late rows, accelerometer and light OK, on-board mic (ch 0) flat.
  Keys 'c' and 'm' were added Nov 29 and have not been run on the board yet.
*/

#include <Wire.h>
#include <SPI.h>
#include <math.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Adafruit_ADS1X15.h>
#include <Adafruit_BME680.h>
#include "SparkFun_BMA400_Arduino_Library.h"

// ---------------------------------------------------------------------------
// User settings
// ---------------------------------------------------------------------------

const unsigned long SAMPLE_PERIOD_US = 10000;   // 100 Hz, same as the earlier assignments
const int MIC_BURST = 4;                        // microphone readings per sample period
const int LIGHT_EVERY_N = 10;                   // one light reading every 10 samples = 10 Hz
const int LCD_EVERY_N_SAMPLES = 100;            // one redraw per second, only if the display is on
const uint32_t I2C_CLOCK_HZ = 400000;
const int US_EVERY_N = 20;                      // one ultrasonic ping every 20 samples = 5 Hz
const int US_PHASE = 5;                         // which of the 20 samples carries the ping (5 is never a light sample)
const unsigned long US_TIMEOUT_US = 6000;       // longest wait for the echo: 6 ms is about 1 m, the payload bay is 0.11 m
const unsigned long ENV_PERIOD_MS = 1000;       // one BME680 reading per second
const bool LCD_ON_AT_START = false;             // a redraw takes about 50 ms, so it is off while recording

// ADS1015 channels (UoT-MIE1050 Pinout sheet). The on-board mic (ch 0) was found dead on Nov 29.
// If an external mic module is wired to another channel, change this or press 'm' while logging.
uint8_t ADC_CH_MIC = 0;
const uint8_t ADC_CH_LIGHT = 2;
#define ADS_ADDR 0x48

// ---------------------------------------------------------------------------
// Pins
// ---------------------------------------------------------------------------

#define TFT_CS 38
#define TFT_RST -1
#define TFT_DC 48
#define LED_PIN 19
#define BUZZER_PIN 7
#define ULTRASONIC_TRIGGER 40
#define ULTRASONIC_ECHO 39
#define BME_ADDR 0x76

// ---------------------------------------------------------------------------
// Hardware objects and state
// ---------------------------------------------------------------------------

Adafruit_ST7789 tft(TFT_CS, TFT_DC, TFT_RST);
Adafruit_ADS1015 ads;
BMA400 accelerometer;
Adafruit_BME680 bme;

bool bmaConnected = false;
bool adsConnected = false;
bool bmeConnected = false;
bool usEnabled = true;
bool envEnabled = true;

// Latest slow-sensor values, sent on the E line
int usMm = -1;
float envT = 0, envRH = 0, envP = 0;
unsigned long envGas = 0, envSeq = 0;
bool bmeBusy = false;
unsigned long bmeReadyAtMs = 0, lastEnvStartMs = 0;
int16_t lastMicFirst = 0, lastMicPp = 0;
bool lcdEnabled = LCD_ON_AT_START;

unsigned long nextSampleUs = 0;
unsigned long lastSampleUs = 0;
unsigned long sampleCount = 0;
unsigned long overruns = 0;
unsigned long lastOverrunPrintMs = 0;

int16_t lightCounts = 0;
unsigned long lightSeq = 0;

const adsGain_t GAINS[3] = {GAIN_ONE, GAIN_TWO, GAIN_FOUR};   // +/-4.096 V, +/-2.048 V, +/-1.024 V
const char* GAIN_NAMES[3] = {"1x (4.096 V)", "2x (2.048 V)", "4x (1.024 V)"};
int gainIndex = 0;

// One ultrasonic ping. Blocks for the echo time (about 0.7 ms in the box), never longer than US_TIMEOUT_US.
int readUltrasonicMm() {
  digitalWrite(ULTRASONIC_TRIGGER, LOW);
  delayMicroseconds(3);
  digitalWrite(ULTRASONIC_TRIGGER, HIGH);
  delayMicroseconds(10);
  digitalWrite(ULTRASONIC_TRIGGER, LOW);
  const unsigned long us = pulseIn(ULTRASONIC_ECHO, HIGH, US_TIMEOUT_US);
  if (us == 0) return -1;
  return (int)lroundf(us * 0.1715f);            // 343 m/s, there and back: mm = us * 0.343 / 2
}

// BME680 without blocking: start a reading when one is due, collect it when it is ready.
void serviceBme(unsigned long nowMs) {
  if (!bmeConnected || !envEnabled) return;
  if (!bmeBusy) {
    if (nowMs - lastEnvStartMs >= ENV_PERIOD_MS) {
      const unsigned long readyAt = bme.beginReading();   // millis() when the result will be ready, 0 on failure
      if (readyAt != 0) { bmeReadyAtMs = readyAt; bmeBusy = true; }
      lastEnvStartMs = nowMs;
    }
  } else if ((long)(millis() - bmeReadyAtMs) >= 0) {
    if (bme.endReading()) {                               // the result is ready, so this only reads registers
      envT = bme.temperature; envRH = bme.humidity; envP = (float)bme.pressure; envGas = bme.gas_resistance;
      envSeq++;
    }
    bmeBusy = false;
  }
}

// Microphone burst: first reading and peak-to-peak
void readMicBurst(int16_t &first, int16_t &pp) {
  int16_t lo = 32767, hi = -32768;
  first = 0;
  for (int i = 0; i < MIC_BURST; i++) {
    const int16_t v = ads.readADC_SingleEnded(ADC_CH_MIC);
    if (i == 0) first = v;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  pp = hi - lo;
}

// ---------------------------------------------------------------------------
// Display: overwrite changing fields only
// ---------------------------------------------------------------------------

void updateDisplay(float ax, float ay, float az, int16_t micPp, unsigned long dtUs) {
  char buf[40];
  tft.setFont(NULL);
  tft.setTextWrap(false);
  tft.setTextSize(2);

  tft.setTextColor(ST77XX_CYAN, ST77XX_BLACK);
  tft.setCursor(5, 43);
  snprintf(buf, sizeof(buf), "|a| %.2f g", sqrtf(ax * ax + ay * ay + az * az));
  tft.printf("%-19s", buf);

  tft.setTextColor(ST77XX_GREEN, ST77XX_BLACK);
  tft.setCursor(5, 65);
  snprintf(buf, sizeof(buf), "L %d  M %d", lightCounts, micPp);
  tft.printf("%-19s", buf);

  tft.setTextColor(sampleCount < 300 ? ST77XX_RED : ST77XX_WHITE, ST77XX_BLACK);
  tft.setCursor(5, 87);
  if (sampleCount < 300) snprintf(buf, sizeof(buf), "HOLD STILL");
  else snprintf(buf, sizeof(buf), "t=%lus late=%lu", sampleCount / 100, overruns);
  tft.printf("%-19s", buf);

  tft.setTextColor(ST77XX_WHITE, ST77XX_BLACK);
  tft.setCursor(5, 109);
  snprintf(buf, sizeof(buf), "dt=%luus", dtUs);
  tft.printf("%-19s", buf);
}

// ---------------------------------------------------------------------------
// Rate check (key 'b')
// ---------------------------------------------------------------------------

void rateCheck() {
  Serial.println("# RATE CHECK start (logging paused)");
  unsigned long sum = 0, worst = 0;

  for (int i = 0; i < 200; i++) {
    const unsigned long t0 = micros();
    accelerometer.getSensorData();
    const unsigned long d = micros() - t0;
    sum += d; if (d > worst) worst = d;
  }
  const unsigned long accelUs = sum / 200;
  Serial.printf("# accel read: mean %lu us, max %lu us\n", accelUs, worst);

  unsigned long micUs = 0, lightUs = 0;
  if (adsConnected) {
    sum = 0; worst = 0;
    int16_t f, pp;
    for (int i = 0; i < 100; i++) {
      const unsigned long t0 = micros();
      readMicBurst(f, pp);
      const unsigned long d = micros() - t0;
      sum += d; if (d > worst) worst = d;
    }
    micUs = sum / 100;
    Serial.printf("# mic burst of %d: mean %lu us, max %lu us (%lu us per reading)\n", MIC_BURST, micUs, worst, micUs / MIC_BURST);
    const unsigned long t0 = micros();
    const int16_t l = ads.readADC_SingleEnded(ADC_CH_LIGHT);
    lightUs = micros() - t0;
    Serial.printf("# light read: %lu us, value %d counts\n", lightUs, l);
  }

  unsigned long t0 = micros();
  Serial.printf("%lu,%lu,%.4f,%.4f,%.4f,%d,%lu,%d,%d\n", millis(), 10000UL, 0.0f, 0.0f, 1.0f, 0, 0UL, 0, 0);
  const unsigned long rowUs = micros() - t0;
  t0 = micros();
  updateDisplay(0.0f, 0.0f, 1.0f, 0, 10000);
  const unsigned long lcdUs = micros() - t0;
  Serial.printf("# row print: %lu us, display update: %lu us\n", rowUs, lcdUs);
  Serial.printf("# worst-case period without display: %lu us of %lu us\n", accelUs + micUs + lightUs + rowUs, SAMPLE_PERIOD_US);
  Serial.println("# RATE CHECK end. If the worst case is above about 7000 us, lower MIC_BURST.");

  if (usEnabled) {
    unsigned long worstUs = 0; int mm = -1;
    for (int i = 0; i < 5; i++) {
      const unsigned long t1 = micros();
      mm = readUltrasonicMm();
      const unsigned long d = micros() - t1;
      if (d > worstUs) worstUs = d;
      delay(60);
    }
    Serial.printf("# ultrasonic ping: worst %lu us of 5, last distance %d mm (-1 = no echo)\n", worstUs, mm);
  }
  Serial.printf("# BME680: %s, readings so far %lu, T %.2f C, RH %.1f %%, P %.0f Pa, gas %lu ohm\n",
                bmeConnected ? "connected" : "NOT detected", envSeq, envT, envRH, envP, envGas);

  nextSampleUs = micros() + SAMPLE_PERIOD_US;
  lastSampleUs = micros();
}

// ---------------------------------------------------------------------------
// Channel scan (key 'c')
// ---------------------------------------------------------------------------

void channelScan() {
  if (!adsConnected) { Serial.println("# channel scan: ADS1015 not detected"); return; }
  Serial.println("# CHANNEL SCAN start, 5 s (logging paused). Clap / cover the light sensor / tap the mic now.");
  int16_t lo[4], hi[4]; long sum[4] = {0, 0, 0, 0}; long n = 0;
  for (int ch = 0; ch < 4; ch++) { lo[ch] = 32767; hi[ch] = -32768; }
  const unsigned long t0 = millis();
  while (millis() - t0 < 5000) {
    for (int ch = 0; ch < 4; ch++) {
      const int16_t v = ads.readADC_SingleEnded(ch);
      if (v < lo[ch]) lo[ch] = v;
      if (v > hi[ch]) hi[ch] = v;
      sum[ch] += v;
    }
    n++;
  }
  for (int ch = 0; ch < 4; ch++) {
    Serial.printf("# ch %d: min %d  max %d  mean %ld  span %d%s%s\n", ch, lo[ch], hi[ch], sum[ch] / n, hi[ch] - lo[ch],
                  ch == ADC_CH_MIC ? "  <- mic" : "", ch == ADC_CH_LIGHT ? "  <- light" : "");
  }
  Serial.printf("# CHANNEL SCAN end (%ld passes, gain %s). A working mic shows a span of tens of counts or more on a clap.\n",
                n, GAIN_NAMES[gainIndex]);
  nextSampleUs = micros() + SAMPLE_PERIOD_US;
  lastSampleUs = micros();
}

// ---------------------------------------------------------------------------
// Setup
// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(500);

  pinMode(LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);      // keep the LED off: it sits in front of the light sensor
  digitalWrite(BUZZER_PIN, LOW);
  pinMode(ULTRASONIC_TRIGGER, OUTPUT);
  pinMode(ULTRASONIC_ECHO, INPUT);
  digitalWrite(ULTRASONIC_TRIGGER, LOW);

  SPIClass* fspi = new SPIClass(FSPI);
  fspi->begin(36, 37, 35);
  tft.init(135, 240);
  tft.setRotation(3);
  tft.fillScreen(ST77XX_BLACK);
  tft.setFont(NULL);
  tft.setTextWrap(false);
  tft.setTextSize(1);
  tft.setTextColor(ST77XX_WHITE);
  tft.setCursor(5, 5);
  tft.print("MIE1050 | PACKAGE LOGGER");
  tft.setTextSize(2);
  tft.setTextColor(ST77XX_YELLOW);
  tft.setCursor(5, 21);
  tft.printf("%lu Hz", 1000000UL / SAMPLE_PERIOD_US);
  if (!LCD_ON_AT_START) {
    tft.setTextColor(ST77XX_GREEN);
    tft.setCursor(5, 50);
    tft.print("RECORDING");
    tft.setTextSize(1);
    tft.setTextColor(ST77XX_WHITE);
    tft.setCursor(5, 80);
    tft.print("display paused to keep 100 Hz");
    tft.setCursor(5, 95);
    tft.print("watch capture.py on the laptop");
  }

  Wire.begin(16, 15);
  Wire.setClock(I2C_CLOCK_HZ);

  bmaConnected = (accelerometer.beginI2C(BMA400_I2C_ADDRESS_DEFAULT) == BMA400_OK);
  if (!bmaConnected) Serial.println("# WARNING: BMA400 not detected");
  if (bmaConnected) {
    accelerometer.setRange(BMA400_RANGE_16G);                       // 12 bits over +/-16 g = about 7.8 mg per step
    accelerometer.setOSR(BMA400_ACCEL_OSR_SETTING_3);
    accelerometer.setDataSource(BMA400_DATA_SRC_ACCEL_FILT_1);
    accelerometer.setFilter1Bandwidth(BMA400_ACCEL_FILT1_BW_1);     // 0.24 x ODR
    accelerometer.setODR(BMA400_ODR_200HZ);                         // 48 Hz bandwidth
  }

  adsConnected = ads.begin(ADS_ADDR, &Wire);
  if (!adsConnected) Serial.println("# WARNING: ADS1015 not detected");
  if (adsConnected) {
    ads.setGain(GAINS[gainIndex]);
    ads.setDataRate(RATE_ADS1015_3300SPS);                          // shortest conversion, about 0.3 ms
  }

  bmeConnected = bme.begin(BME_ADDR);
  if (!bmeConnected) Serial.println("# WARNING: BME680 not detected");
  if (bmeConnected) {
    bme.setTemperatureOversampling(BME680_OS_2X);
    bme.setHumidityOversampling(BME680_OS_2X);
    bme.setPressureOversampling(BME680_OS_4X);
    bme.setIIRFilterSize(BME680_FILTER_SIZE_3);
    bme.setGasHeater(320, 150);                                     // 320 C for 150 ms: the gas resistance needs the heater
  }

  Serial.printf("# slow sensors: ultrasonic every %d samples (timeout %lu us), BME680 %s every %lu ms (T, RH, P, gas). Sent as E lines.\n",
                US_EVERY_N, US_TIMEOUT_US, bmeConnected ? "on" : "NOT DETECTED", ENV_PERIOD_MS);
  Serial.println("# E line: E,time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq");
  Serial.printf("# package_logger: sample_period_us=%lu mic_burst=%d light_every_n=%d i2c_hz=%lu\n",
                SAMPLE_PERIOD_US, MIC_BURST, LIGHT_EVERY_N, (unsigned long)I2C_CLOCK_HZ);
  Serial.printf("# accel: +/-16 g, ODR 200 Hz, filter 0.24 x ODR (48 Hz), OSR 3. adc: gain %s, 3300 SPS, mic ch %d, light ch %d\n",
                GAIN_NAMES[gainIndex], ADC_CH_MIC, ADC_CH_LIGHT);
  Serial.println("# keys: b = rate check, l = display on/off, g = ADC gain, c = channel scan, m = next mic channel, u = ultrasonic on/off, e = BME680 on/off. Keep the box still for the first 2 s.");
  Serial.println("time_ms,dt_us,ax_g,ay_g,az_g,light,light_seq,mic_raw,mic_pp");

  lastSampleUs = micros();
  nextSampleUs = lastSampleUs + SAMPLE_PERIOD_US;
}

// ---------------------------------------------------------------------------
// Main loop: fixed-period sampling (10 ms)
// ---------------------------------------------------------------------------

void loop() {
  if (Serial.available()) {
    const char c = Serial.read();
    if (c == 'b') rateCheck();
    if (c == 'c') channelScan();
    if (c == 'm') {
      do { ADC_CH_MIC = (ADC_CH_MIC + 1) % 4; } while (ADC_CH_MIC == ADC_CH_LIGHT);
      Serial.printf("# mic channel now %d\n", ADC_CH_MIC);
    }
    if (c == 'u') { usEnabled = !usEnabled; Serial.printf("# ultrasonic pings %s\n", usEnabled ? "on" : "off"); }
    if (c == 'e') { envEnabled = !envEnabled; Serial.printf("# BME680 readings %s\n", envEnabled ? "on" : "off"); }
    if (c == 'l') { lcdEnabled = !lcdEnabled; Serial.printf("# display updates %s\n", lcdEnabled ? "on" : "off"); }
    if (c == 'g' && adsConnected) {
      gainIndex = (gainIndex + 1) % 3;
      ads.setGain(GAINS[gainIndex]);
      Serial.printf("# adc gain %s\n", GAIN_NAMES[gainIndex]);
    }
  }

  const unsigned long nowUs = micros();
  if ((long)(nowUs - nextSampleUs) < 0) return;

  const unsigned long dtUs = nowUs - lastSampleUs;
  lastSampleUs = nowUs;
  nextSampleUs += SAMPLE_PERIOD_US;

  if ((long)(nowUs - nextSampleUs) > 0) {
    nextSampleUs = nowUs + SAMPLE_PERIOD_US;
    overruns++;
    if (millis() - lastOverrunPrintMs > 1000) {
      lastOverrunPrintMs = millis();
      Serial.printf("# OVERTIME %lu: a sample came %lu us after the previous one (period %lu us)\n", overruns, dtUs, SAMPLE_PERIOD_US);
    }
  }

  // 1. Accelerometer first, so nothing below can delay this sample
  float ax = NAN, ay = NAN, az = NAN;
  if (bmaConnected) {
    accelerometer.getSensorData();
    ax = accelerometer.data.accelX;
    ay = accelerometer.data.accelY;
    az = accelerometer.data.accelZ;
  }

  // 2. Microphone burst every sample (not on an ultrasonic sample), light every 10th sample
  const bool pingNow = usEnabled && (sampleCount % US_EVERY_N == US_PHASE);
  int16_t micFirst = lastMicFirst, micPp = lastMicPp;
  if (adsConnected) {
    if (!pingNow) { readMicBurst(micFirst, micPp); lastMicFirst = micFirst; lastMicPp = micPp; }
    if (sampleCount % LIGHT_EVERY_N == 0) {
      lightCounts = ads.readADC_SingleEnded(ADC_CH_LIGHT);
      lightSeq++;
    }
  }

  // 3. One CSV row
  Serial.printf("%lu,%lu,%.4f,%.4f,%.4f,%d,%lu,%d,%d\n", millis(), dtUs, ax, ay, az, lightCounts, lightSeq, micFirst, micPp);

  // 4. Slow sensors, after the row so they cannot delay it. One E line 5 times per second.
  if (pingNow) usMm = readUltrasonicMm();
  serviceBme(millis());
  if (sampleCount % US_EVERY_N == US_PHASE) {
    Serial.printf("E,%lu,%d,%.2f,%.1f,%.0f,%lu,%lu\n", millis(), usEnabled ? usMm : -1, envT, envRH, envP, envGas, envSeq);
  }

  // 5. Display once per second, only if switched on
  sampleCount++;
  if (lcdEnabled && sampleCount % LCD_EVERY_N_SAMPLES == 0) updateDisplay(ax, ay, az, micPp, dtUs);
}
