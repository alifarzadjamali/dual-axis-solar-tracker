/*
 * Open-loop dual-axis polar solar tracker, Arduino Mega 2560.
 *
 * Reconstruction of the control flowchart (Fig. 3) and block diagram (Fig. 4) of
 * Gitifar et al., Modares Mechanical Engineering 23(2):127-138, 2023,
 * doi:10.52547/mme.23.2.127. This is not the original laboratory code. Pin
 * assignments, encoder resolution, home switches and the tracking period are
 * assumptions; the gains, gear ratio, site and sequence follow the paper.
 *
 * Hardware (Table 1): Arduino Mega 2560, DS1307 RTC (I2C), L298N dual H-bridge,
 * two 13.5 V DC gearmotors with incremental encoders, two 1:50 worm gearboxes.
 *
 * Sequence:
 *   1. Home CL and DE to the reference position (home switch, encoder zeroed).
 *   2. Wait for T1. Set DE once to 90 - noon altitude (eq. 13b).
 *   3. Every Ts, read the RTC and move CL to the hour angle (eq. 13a).
 *      With EXACT_TRACKING, move CL and DE to the eq. 12 angles instead.
 *   4. After T2, return both axes to the reference and wait for the next day.
 * A move ends when the encoder reads the target; the motor is then switched off
 * and the self-locking worm gearbox holds the panel without power.
 */

#include <Wire.h>
#include <RTClib.h>
#include <math.h>

// ---------------------------------------------------------------- site and timing
const float LATITUDE = 35.8;     // deg N, Tehran (paper)
const float LONGITUDE = 51.4;    // deg E, Tehran (paper)
const float UTC_OFFSET = 3.5;    // h, RTC keeps local standard time
const float T1_HOUR = 9.0;       // start of tracking, local clock
const float T2_HOUR = 15.5;      // end of tracking, local clock
const unsigned long TS_MS = 60000UL;  // tracking period Ts

// false: the paper's law (eq. 13), DE once a day and CL at 15 deg/h.
// true: both axes follow eq. 12, and an axis moves only when it is off by the dead-band.
const bool EXACT_TRACKING = false;
const float DEAD_BAND_DEG = 0.5;

// ---------------------------------------------------------------- drive
const float GEAR_RATIO = 50.0;          // worm gearbox 1:50
const float COUNTS_PER_REV = 360.0;     // encoder counts per gearmotor output rev
const float SUPPLY_V = 13.5;            // motor supply
const long TOLERANCE_COUNTS = 1;        // move ends within one count
const unsigned long CONTROL_DT_MS = 10; // PI loop period
const unsigned long MOVE_TIMEOUT_MS = 900000UL;
const float HOME_TRAVEL_DEG = 110.0;    // homing search range on each side of the start
const float HOME_MS_PER_DEG = 10000.0;  // time allowed: slower than 0.1 deg/s means a stall

struct Axis {
  const char *name;
  uint8_t pwmPin, in1Pin, in2Pin, encA, encB, homePin;
  float kp, ki;
  volatile long count;
  float integral;
};

// PI gains from the paper: CL Kp = 10, Ki = 1; DE Kp = 10, Ki = 2.
// Error in degrees at the encoder shaft, output in volts.
Axis CL = {"CL", 5, 22, 23, 2, 4, 30, 10.0, 1.0, 0, 0.0};
Axis DE = {"DE", 6, 24, 25, 3, 26, 31, 10.0, 2.0, 0, 0.0};

RTC_DS1307 rtc;

// ---------------------------------------------------------------- encoders
void clEncoderISR() { CL.count += (digitalRead(CL.encA) == digitalRead(CL.encB)) ? 1 : -1; }
void deEncoderISR() { DE.count += (digitalRead(DE.encA) == digitalRead(DE.encB)) ? 1 : -1; }

long readCount(Axis &ax) {
  noInterrupts();
  long c = ax.count;
  interrupts();
  return c;
}

float axisDeg(Axis &ax) { return readCount(ax) * 360.0 / COUNTS_PER_REV / GEAR_RATIO; }

// ---------------------------------------------------------------- motor driver
void drive(Axis &ax, float volts) {
  volts = constrain(volts, -SUPPLY_V, SUPPLY_V);
  int duty = (int)(fabs(volts) / SUPPLY_V * 255.0 + 0.5);
  digitalWrite(ax.in1Pin, volts > 0 ? HIGH : LOW);
  digitalWrite(ax.in2Pin, volts < 0 ? HIGH : LOW);
  analogWrite(ax.pwmPin, duty);
}

void stopMotor(Axis &ax) {
  analogWrite(ax.pwmPin, 0);
  digitalWrite(ax.in1Pin, LOW);
  digitalWrite(ax.in2Pin, LOW);
}

// ---------------------------------------------------------------- PI move
bool moveTo(Axis &ax, float targetDeg) {
  const float degPerCount = 360.0 / COUNTS_PER_REV;
  long targetCounts = lround(targetDeg * GEAR_RATIO / degPerCount);
  ax.integral = 0.0;
  unsigned long start = millis();
  unsigned long last = start;
  while (millis() - start < MOVE_TIMEOUT_MS) {
    long errCounts = targetCounts - readCount(ax);
    if (labs(errCounts) <= TOLERANCE_COUNTS) {
      stopMotor(ax);
      return true;
    }
    unsigned long now = millis();
    if (now - last < CONTROL_DT_MS) continue;
    float dt = (now - last) / 1000.0;
    last = now;
    float err = errCounts * degPerCount;
    float raw = ax.kp * err + ax.ki * (ax.integral + err * dt);
    float out = constrain(raw, -SUPPLY_V, SUPPLY_V);
    // Conditional integration (anti-windup).
    if (!(out != raw && (err > 0) == (raw > 0))) ax.integral += err * dt;
    drive(ax, out);
  }
  stopMotor(ax);
  Serial.print(F("FAULT: move timeout on "));
  Serial.println(ax.name);
  return false;
}

// Drive one way until the home switch closes, the axis has turned travelDeg, or time runs out.
bool seekHome(Axis &ax, float volts, float travelDeg) {
  float startDeg = axisDeg(ax);
  const unsigned long limitMs = (unsigned long)(travelDeg * HOME_MS_PER_DEG);
  unsigned long start = millis();
  bool found = digitalRead(ax.homePin) == LOW;
  while (!found && fabs(axisDeg(ax) - startDeg) < travelDeg && millis() - start < limitMs) {
    drive(ax, volts);
    found = digitalRead(ax.homePin) == LOW;
  }
  stopMotor(ax);
  return found;
}

// Find the home switch and zero the encoder (reference position). After a power cut
// the axis can be on either side of the switch, so both directions are searched. The
// encoder is zeroed only at the switch: a wrong zero would offset every later move.
bool home(Axis &ax) {
  bool found = seekHome(ax, -0.5 * SUPPLY_V, HOME_TRAVEL_DEG) ||
               seekHome(ax, 0.5 * SUPPLY_V, 2.0 * HOME_TRAVEL_DEG);
  if (!found) {
    Serial.print(F("FAULT: home switch not found on "));
    Serial.println(ax.name);
    return false;
  }
  noInterrupts();
  ax.count = 0;
  interrupts();
  return true;
}

// ---------------------------------------------------------------- sun (NOAA)
// Returns declination (deg) and equation of time (min) for a UTC instant given
// as days since J2000.0 (2000-01-01 12:00 UTC).
void noaa(float daysJ2000, float &declDeg, float &eotMin) {
  float t = daysJ2000 / 36525.0;
  float l0 = fmod(280.46646 + t * (36000.76983 + t * 0.0003032), 360.0);
  float m = 357.52911 + t * (35999.05029 - 0.0001537 * t);
  float e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
  float mr = radians(m);
  float c = sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t)) + sin(2 * mr) * (0.019993 - 0.000101 * t) +
            sin(3 * mr) * 0.000289;
  float om = 125.04 - 1934.136 * t;
  float appLong = l0 + c - 0.00569 - 0.00478 * sin(radians(om));
  float meanObliq = 23.0 + (26.0 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60.0) / 60.0;
  float obliq = meanObliq + 0.00256 * cos(radians(om));
  declDeg = degrees(asin(sin(radians(obliq)) * sin(radians(appLong))));
  float y = tan(radians(obliq) / 2.0);
  y *= y;
  float l0r = radians(l0);
  eotMin = 4.0 * degrees(y * sin(2 * l0r) - 2 * e * sin(mr) + 4 * e * y * sin(mr) * cos(2 * l0r) -
                         0.5 * y * y * sin(4 * l0r) - 1.25 * e * e * sin(2 * mr));
}

float daysSinceJ2000(const DateTime &local) {
  // RTClib unixtime is seconds since 1970 in the RTC's own time (local standard).
  long utc = (long)local.unixtime() - (long)(UTC_OFFSET * 3600.0);
  return (utc - 946728000L) / 86400.0;
}

float clockHours(const DateTime &t) { return t.hour() + t.minute() / 60.0 + t.second() / 3600.0; }

// Hour angle (deg, positive before noon, eq. 6) at a local clock time.
float hourAngle(const DateTime &local) {
  float decl, eot;
  noaa(daysSinceJ2000(local), decl, eot);
  float solarMin = clockHours(local) * 60.0 + eot + 4.0 * LONGITUDE - 60.0 * UTC_OFFSET;
  return 15.0 * (12.0 - solarMin / 60.0);
}

// Eq. 13b: DE = 90 - noon altitude = latitude - declination.
float dailyDeclinationAxis(const DateTime &local) {
  float decl, eot;
  DateTime noon(local.year(), local.month(), local.day(), 12, 0, 0);
  noaa(daysSinceJ2000(noon), decl, eot);
  float noonAltitude = degrees(asin(sin(radians(decl)) * sin(radians(LATITUDE)) +
                                    cos(radians(decl)) * cos(radians(LATITUDE))));
  return 90.0 - noonAltitude;
}

// Eq. 12 from the sun vector: x west, y toward the equator, z up.
void exactAngles(const DateTime &local, float &clDeg, float &deDeg) {
  float decl, eot;
  noaa(daysSinceJ2000(local), decl, eot);
  float d = radians(decl), w = radians(hourAngle(local)), lat = radians(LATITUDE);
  float x = -cos(d) * sin(w);
  float y = cos(d) * cos(w) * sin(lat) - sin(d) * cos(lat);
  float z = cos(d) * cos(w) * cos(lat) + sin(d) * sin(lat);
  clDeg = degrees(asin(constrain(x, -1.0, 1.0)));
  deDeg = degrees(atan2(y, z));
}

// One tracking step. Returns false if a move failed.
bool track(const DateTime &local) {
  if (!EXACT_TRACKING) return moveTo(CL, -hourAngle(local));  // constant 15 deg/h (eq. 13a)
  float cl, de;
  exactAngles(local, cl, de);
  bool ok = true;
  // Turning DE by e moves the panel normal by about e cos(CL).
  if (fabs(de - axisDeg(DE)) * cos(radians(cl)) > DEAD_BAND_DEG) ok = moveTo(DE, de);
  if (ok && fabs(cl - axisDeg(CL)) > DEAD_BAND_DEG) ok = moveTo(CL, cl);
  return ok;
}

// ---------------------------------------------------------------- main loop
// FAULT is latched: both motors stay off (the worms hold the panel) until a reset.
enum State { WAIT_START, TRACKING, RETURNED, FAULT };
State state = WAIT_START;
unsigned long lastTrack = 0;
uint8_t trackedDay = 0;

void setupAxis(Axis &ax) {
  pinMode(ax.pwmPin, OUTPUT);
  pinMode(ax.in1Pin, OUTPUT);
  pinMode(ax.in2Pin, OUTPUT);
  pinMode(ax.encA, INPUT_PULLUP);
  pinMode(ax.encB, INPUT_PULLUP);
  pinMode(ax.homePin, INPUT_PULLUP);
  stopMotor(ax);
}

void setup() {
  Serial.begin(115200);
  setupAxis(CL);
  setupAxis(DE);
  attachInterrupt(digitalPinToInterrupt(CL.encA), clEncoderISR, CHANGE);
  attachInterrupt(digitalPinToInterrupt(DE.encA), deEncoderISR, CHANGE);
  Wire.begin();
  if (!rtc.begin() || !rtc.isrunning()) {
    Serial.println(F("FAULT: RTC not running"));
    while (true) {}
  }
  if (!home(CL) || !home(DE)) state = FAULT;
}

void loop() {
  DateTime now = rtc.now();
  float h = clockHours(now);

  switch (state) {
    case WAIT_START:
      if (h >= T1_HOUR && h < T2_HOUR && now.day() != trackedDay) {
        bool ok = moveTo(DE, dailyDeclinationAxis(now))  // once a day (eq. 13b)
                  && track(now);                         // CL sign: eq. 11 frame
        lastTrack = millis();
        trackedDay = now.day();
        state = ok ? TRACKING : FAULT;
      }
      break;

    case TRACKING:
      if (h >= T2_HOUR) {
        state = moveTo(CL, 0.0) && moveTo(DE, 0.0) ? RETURNED : FAULT;
      } else if (millis() - lastTrack >= TS_MS) {
        lastTrack += TS_MS;
        if (!track(now)) state = FAULT;
      }
      break;

    case RETURNED:
      if (now.day() != trackedDay) state = WAIT_START;
      break;

    case FAULT:
      stopMotor(CL);
      stopMotor(DE);
      break;
  }
}
