#include <Arduino.h>
#include <TMCStepper.h>

#define RX        2 // Communication for all steppers
#define TX        3

#define EN_ALL    4 // Enable pin for all steppers

// all x pins
#define X_STEP   A5 //stepping the x stepper
#define X_DIR    A4

#define X_L       8 // Touch sensors for the x stepper
#define X_R       9

#define X_HOME    5 // The homming detection pin for the x stepepr

// all y pins
#define Y_STEP   A3 //stepping the y stepper
#define Y_DIR    A2

#define Y_L      10 // Touch sensors for the y stepper
#define Y_R      11

#define Y_HOME    6 // The homming detection pin for the y stepepr

// all z pins
#define Z_STEP   A1 //stepping the z stepper
#define Z_DIR    A0

#define Z_L      12 // Touch sensors for the z stepper
#define Z_R      13

#define Z_HOME    7 // The homming detection pin for the z stepepr

// all stepper settings
#define STALL_VALUE      50 // The sensitivity of the stall detection [0-255]
#define STALL_DETECT    200 // When the stall pins output higher than this value, a stall occurs
#define TOFF_VALUE        4 // The decay rate of the stepper, chaging how much noise the stepper makes[1-15]
#define DRIVER_ADDRESS 0b00 // TMC2209 Driver address according to MS1 and MS2
#define R_SENSE       0.11f // 
#define STEPPER_DELAY  8 // the speed that thes stepper moves at | lower number higher speed

#define X_ADDRESS      0b00 //
#define Y_ADDRESS      0b01
#define Z_ADDRESS      0b10

#define INDEX 10

#define UPPER_RANGE    1000
#define LOWER_RANGE   -1000

#define X_ON           true // determines if the x stepper is on
#define Y_ON          true // determines if the y stepper is on
#define Z_ON          false // determines if the z stepper is on

int sensorValue = 0;
int stalled = 0;

bool isMoving = false;
bool moved = false;

String rc;
char buff[20];

// x setup
TMC2209Stepper X_driver(RX, TX, R_SENSE, X_ADDRESS);

int X_LSTATE = LOW; // touch sensor state left  x
int X_RSTATE = LOW; // touch sensor state right x

int X_temp = 0; //temp storage for new recived location

int x = 0;

char X_COM = "s";

// y setup
TMC2209Stepper Y_driver(RX, TX, R_SENSE, Y_ADDRESS);

int Y_LSTATE = LOW; // touch sensor state left  y
int Y_RSTATE = LOW; // touch sensor state right y

int Y_temp = 0; //temp storage for new recived location

int y = 0;

char Y_COM = "s";

// z setup
TMC2209Stepper Z_driver(RX, TX, R_SENSE, Z_ADDRESS);

int Z_LSTATE = LOW; // touch sensor state left  z
int Z_RSTATE = LOW; // touch sensor state right z

int Z_temp = 0; //temp storage for new recived location

int z = 0;

char Z_COM = "s";

using namespace TMC2209_n;

void setup() {

  pinMode(INDEX, OUTPUT);

  pinMode(EN_ALL, OUTPUT);
  digitalWrite(EN_ALL, LOW);
  
  Serial.begin(115200);         // Init serial port and set baudrate
  while(!Serial);               // Wait for serial port to connect
  Serial.println("\nStart...");

  if (X_ON)
  {
    X_driver.beginSerial(115200);
    X_driver.begin();
    X_driver.toff(TOFF_VALUE);
    X_driver.blank_time(24);
    X_driver.rms_current(400); // mA
    X_driver.microsteps(1);
    X_driver.TCOOLTHRS(0xFFFFF); // 20bit max | Lower threshold velocity for switching on smart energy CoolStep and StallGuard to DIAG output
    X_driver.semin(5); // [0-15] If SG_RESULT goes below this threshold, CoolStep increases the current to both coils. | 0 to disable
    X_driver.semax(2); // [0-15] | If SG is sampled equal to or above this threshold enough times,
    X_driver.sedn(0b01); // Sets the number of StallGuard2 readings above the upper threshold necessary
    X_driver.SGTHRS(STALL_VALUE);

    pinMode(X_L, INPUT);
    pinMode(X_R, INPUT);
    pinMode(X_HOME, INPUT);
    pinMode(X_STEP, OUTPUT);
    pinMode(X_DIR, OUTPUT);

    Serial.print("\nTesting X...");
    uint8_t X_result = X_driver.test_connection();

    if (X_result) {
      Serial.println("X failed!");
      Serial.print("Likely cause: ");
      switch(X_result) {
          case 1: Serial.println("loose connection"); break;
          case 2: Serial.println("no power"); break;
      }
      Serial.println("Fix the problem and reset board.");
      delay(100);
      abort();
    }
  }

  if (Y_ON)
  {
    Y_driver.beginSerial(115200);
    Y_driver.begin();
    Y_driver.toff(TOFF_VALUE);
    Y_driver.blank_time(24);
    Y_driver.rms_current(400); // mA
    Y_driver.microsteps(1);
    Y_driver.TCOOLTHRS(0xFFFFF); // 20bit max | Lower threshold velocity for switching on smart energy CoolStep and StallGuard to DIAG output
    Y_driver.semin(5); // [0-15] If SG_RESULT goes below this threshold, CoolStep increases the current to both coils. | 0 to disable
    Y_driver.semax(2); // [0-15] | If SG is sampled equal to or above this threshold enough times,
    Y_driver.sedn(0b01); // Sets the number of StallGuard2 readings above the upper threshold necessary
    Y_driver.SGTHRS(STALL_VALUE);

    pinMode(Y_L, INPUT);
    pinMode(Y_R, INPUT);
    pinMode(Y_HOME, INPUT);
    pinMode(Y_STEP, OUTPUT);
    pinMode(Y_DIR, OUTPUT);

    Serial.print("\nTesting Y...");
    uint8_t Y_result = Y_driver.test_connection();

    if (Y_result) {
      Serial.println("Y failed!");
      Serial.print("Likely cause: ");
      switch(Y_result) {
          case 1: Serial.println("loose connection"); break;
          case 2: Serial.println("no power"); break;
      }
      Serial.println("Fix the problem and reset board.");
      delay(100);
      abort();
    }
  }

  if (Z_ON)
    {
      Z_driver.beginSerial(115200);
      Z_driver.begin();
      Z_driver.toff(TOFF_VALUE);
      Z_driver.blank_time(24);
      Z_driver.rms_current(400); // mA
      Z_driver.microsteps(1);
      Z_driver.TCOOLTHRS(0xFFFFF); // 20bit max | Lower threshold velocity for switching on smart energy CoolStep and StallGuard to DIAG output
      Z_driver.semin(5); // [0-15] If SG_RESULT goes below this threshold, CoolStep increases the current to both coils. | 0 to disable
      Z_driver.semax(2); // [0-15] | If SG is sampled equal to or above this threshold enough times,
      Z_driver.sedn(0b01); // Sets the number of StallGuard2 readings above the upper threshold necessary
      Z_driver.SGTHRS(STALL_VALUE);

      pinMode(Z_L, INPUT);
      pinMode(Z_R, INPUT);
      pinMode(Z_HOME, INPUT);
      pinMode(Z_STEP, OUTPUT);
      pinMode(Z_DIR, OUTPUT);

      Serial.print("\nTesting Z...");
      uint8_t Z_result = Z_driver.test_connection();

      if (Z_result) {
        Serial.println("Z failed!");
        Serial.print("Likely cause: ");
        switch(Z_result) {
            case 1: Serial.println("loose connection"); break;
            case 2: Serial.println("no power"); break;
        }
        Serial.println("Fix the problem and reset board.");
        delay(100);
        abort();
      }
  }

  Serial.println("OK");
}


void moveTo(int location, int axis) {
  if (axis == 0) {
    while (location != x) {
      if (location > x) {
        spin(0,0);
      }
      else if (location < x) {
        spin(0,1);
      }
    }
  }
  if (axis == 1) {
    while (location != y) {
      if (location > y) {
        spin(1,0);
      }
      else if (location < y) {
        spin(1,1);
      }
    }
  }
  if (axis == 2) {
    while (location != y) {
      if (location > y) {
        spin(2,0);
      }
      else if (location < y) {
        spin(2,1);
      }
    }
  }
}

void spin(int axis, int direction)
{
  if (axis == 0)
  {
    if (direction == 0)
    {
      digitalWrite(X_DIR, LOW);
      digitalWrite(X_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(X_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
    else if (direction == 1)
    {
      digitalWrite(X_DIR, HIGH);
      digitalWrite(X_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(X_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
  }
  else if (axis == 1)
  {
    if (direction == 0)
    {
      digitalWrite(Y_DIR, LOW);
      digitalWrite(Y_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(Y_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
    else if (direction == 1)
    {
      digitalWrite(Y_DIR, HIGH);
      digitalWrite(Y_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(Y_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
  }
  else if (axis == 2)
  {
    if (direction == 0)
    {
      digitalWrite(Z_DIR, LOW);
      digitalWrite(Z_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(Z_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
    else if (direction == 1)
    {
      digitalWrite(Z_DIR, HIGH);
      digitalWrite(Z_STEP, HIGH);
      delayMicroseconds(STEPPER_DELAY);
      digitalWrite(Z_STEP, LOW);
      delayMicroseconds(STEPPER_DELAY);
    }
  }
}

bool stepCheck()
{
  // if (x > UPPER_RANGE)
  // {
  //   x = UPPER_RANGE;
  //   return false;
  // }
  // else if (x < LOWER_RANGE)
  // {
  //   x = LOWER_RANGE;
  //   return false;
  // }
  // if (y > UPPER_RANGE)
  // {
  //   y = UPPER_RANGE;
  //   return false;
  // }
  // else if (y < LOWER_RANGE)
  // {
  //   y = LOWER_RANGE;
  //   return false;
  // }
  // if (z > UPPER_RANGE)
  // {
  //   z = UPPER_RANGE;
  //   return false;
  // }
  // else if (z < LOWER_RANGE)
  // {
  //   z = LOWER_RANGE;
  //   return false;
  // }
  return true;
}

// Look for message from the pi
void recvWithStartEndMarkers() {
  if (Serial.available() > 0) {
      
      rc = Serial.readString(); 
      rc.toCharArray(buff, 20);
      sscanf(buff, "<%d %d %d %c %c %c>", &X_temp, &Y_temp, &Z_temp, &X_COM, &Y_COM, &Z_COM);

      if (x != X_temp) {
        moveTo(X_temp, 0);
      }
      if (y != Y_temp) {
        moveTo(Y_temp, 1);
      }
      if (z != Z_temp) {
        moveTo(Z_temp, 2);
      }

      if (X_COM == "h") // home x direction
      {
        homeX();
      }
      else if (X_COM == "s")
      {
        sendToPython();
        X_COM == "x";
      }
      if (Y_COM == "h") // home y direction
      {
        homeY();
      }
      else if (Y_COM == "s")
      {
        sendToPython();
        Y_COM = "y";
      }
      if (Z_COM == "h") // home z direction
      {
        homeZ();
      }
      else if (Z_COM == "s")
      {
        sendToPython();
        Z_COM = "z";
      }
  } 
}

// Send all coordinates to pi for update
void sendToPython() {
    Serial.print("<");
    Serial.print(x);
    Serial.print(" ");
    Serial.print(y);
    Serial.print(" ");
    Serial.print(z);
    Serial.print(">");
    delay(100); 
}

void homeX()
{
  while (digitalRead(X_HOME) < STALL_DETECT)
  {
    spin(0,0);
  }
  // reset x related variables for
  x = 0;
  X_COM = "x";
}

void homeY()
{
  while (digitalRead(Y_HOME) < STALL_DETECT)
  {
    spin(1,0);
  }
  // reset y related variables for
  y = 0;
  Y_COM = "y";
}

void homeZ()
{
  while (digitalRead(Z_HOME) < STALL_DETECT)
  {
    spin(2,0);
  }
  // reset z related variables for
  z = 0;
  Z_COM = "z";
}

void loop()
{
  if (!(moved || isMoving))
  {
    //recvWithStartEndMarkers();
  }
  if (!isMoving && moved)
  {
    sendToPython();
    moved = false;
  }

  // Read the input of each touch sensor
  X_LSTATE  = digitalRead(X_L);
  X_RSTATE = digitalRead(X_R);

  Y_LSTATE  = digitalRead(Y_L);
  Y_RSTATE = digitalRead(Y_R);

  Z_LSTATE  = digitalRead(Z_L);
  Z_RSTATE = digitalRead(Z_R);

  if(X_LSTATE == HIGH || X_COM == "i"){
    x--;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(0,0);
    }
  }
  else if(X_RSTATE == HIGH || X_COM == "j")
  {
    x++;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(0,1);
    }
  }
  else if(Y_LSTATE == HIGH || Y_COM == "i"){
    y--;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(1,0);
    }
  }
  else if(Y_RSTATE == HIGH || Y_COM == "j")
  {
    y++;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(1,1);
    }
  }
  else if(Z_LSTATE == HIGH || Z_COM == "i"){
    z--;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(2,0);
    }
  }
  else if(Z_RSTATE == HIGH || Z_COM == "j")
  {
    z++;
    isMoving = true;
    moved = true;
    if (stepCheck())
    {
      spin(2,1);
    }
  }
  else
  {
    isMoving = false;
  }

  delayMicroseconds(10);
}

