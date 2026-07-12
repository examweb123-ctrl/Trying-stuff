# Computer Vision Rhythm Game: Step-by-Step Learning Path

## Project Overview
Build a "Guitar Hero" style game where you hit falling tiles by tapping your fingers in the air, detected via webcam.

**Tech Stack:** Python, OpenCV, MediaPipe, Pygame (optional for audio)

---

## Phase 1: Setup & First Steps (Day 1-2)

### What You'll Learn
- Installing Python libraries
- Accessing webcam feed
- Understanding coordinate systems (x, y positions)

### Step 1.1: Install Dependencies
```bash
pip install opencv-python mediapipe numpy
```

### Step 1.2: Basic Webcam Feed
Create `step1_webcam.py`:
```python
import cv2

cap = cv2.VideoCapture(0)

while True:
    success, img = cap.read()
    if not success:
        break
    
    cv2.imshow("Webcam", img)
    
    # Press 'q' to quit
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
```
**What this does:** Opens your camera and displays it in a window.

### Step 1.3: Add Hand Tracking
Create `step2_hand_tracking.py`:
```python
import cv2
import mediapipe as mp

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

while True:
    success, img = cap.read()
    if not success:
        continue
    
    # Convert BGR to RGB (MediaPipe expects RGB)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    # Process hand detection
    results = hands.process(img_rgb)
    
    if results.multi_hand_landmarks:
        for hand_lms in results.multi_hand_landmarks:
            # Draw landmarks on hand
            mp_draw.draw_landmarks(img, hand_lms, mp_hands.HAND_CONNECTIONS)
            
            # Print fingertip positions (landmark 8 = index finger tip)
            h, w, _ = img.shape
            index_tip = hand_lms.landmark[8]
            x, y = int(index_tip.x * w), int(index_tip.y * h)
            print(f"Index finger at: ({x}, {y})")
    
    cv2.imshow("Hand Tracking", img)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
```
**What this does:** Detects your hand and draws 21 points (landmarks) on it. Prints index finger position.

**Key Concept:** MediaPipe returns normalized coordinates (0.0 to 1.0). Multiply by image width/height to get pixel positions.

---

## Phase 2: Gesture Detection (Day 3-4)

### What You'll Learn
- Detecting specific gestures (pinch, tap)
- Calculating distance between points
- Adding state logic (pressed vs released)

### Step 2.1: Detect Pinch Gesture
Create `step3_pinch_detection.py`:
```python
import cv2
import mediapipe as mp
import math

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1)
mp_draw = mp.solutions.drawing_utils

def calculate_distance(p1, p2):
    """Calculate distance between two points"""
    return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

cap = cv2.VideoCapture(0)
pinch_threshold = 50  # Distance in pixels to consider a pinch

while True:
    success, img = cap.read()
    if not success:
        continue
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)
    
    is_pinching = False
    
    if results.multi_hand_landmarks:
        for hand_lms in results.multi_hand_landmarks:
            mp_draw.draw_landmarks(img, hand_lms, mp_hands.HAND_CONNECTIONS)
            
            h, w, _ = img.shape
            
            # Get index finger tip (landmark 8) and thumb tip (landmark 4)
            index_tip = hand_lms.landmark[8]
            thumb_tip = hand_lms.landmark[4]
            
            x1, y1 = int(index_tip.x * w), int(index_tip.y * h)
            x2, y2 = int(thumb_tip.x * w), int(thumb_tip.y * h)
            
            distance = calculate_distance((x1, y1), (x2, y2))
            
            # Draw circle at fingertips
            cv2.circle(img, (x1, y1), 15, (0, 255, 0), -1)
            cv2.circle(img, (x2, y2), 15, (0, 0, 255), -1)
            
            # Check for pinch
            if distance < pinch_threshold:
                is_pinching = True
                cv2.putText(img, "PINCH!", (50, 50), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Show distance value
            cv2.putText(img, f"Distance: {int(distance)}", (50, 100),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    # Change background color when pinching
    if is_pinching:
        img[:] = (200, 200, 255)  # Light blue
    
    cv2.imshow("Pinch Detection", img)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
```

**What this does:** Detects when you pinch thumb and index finger together.

---

## Phase 3: Building the Game (Day 5-7)

### What You'll Learn
- Game loop structure
- Creating moving objects (tiles)
- Collision detection
- Score tracking

### Step 3.1: Simple Falling Tiles Game
Create `step4_game.py`:
```python
import cv2
import mediapipe as mp
import random
import time

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1)
mp_draw = mp.solutions.drawing_utils

class Tile:
    def __init__(self, width, height):
        self.x = random.randint(50, width - 50)
        self.y = -50
        self.speed = 5
        self.width = 60
        self.height = 60
        self.active = True
    
    def update(self):
        self.y += self.speed
        if self.y > height:
            self.active = False
    
    def draw(self, img):
        if self.active:
            cv2.rectangle(img, (self.x, self.y), 
                         (self.x + self.width, self.y + self.height),
                         (0, 255, 255), -1)
            cv2.rectangle(img, (self.x, self.y), 
                         (self.x + self.width, self.y + self.height),
                         (255, 255, 255), 2)

def check_collision(finger_x, finger_y, tile):
    """Check if finger is inside tile"""
    return (tile.x < finger_x < tile.x + tile.width and
            tile.y < finger_y < tile.y + tile.height)

cap = cv2.VideoCapture(0)
h, w = 480, 640
cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)

tiles = []
score = 0
last_spawn_time = time.time()
spawn_interval = 1.5  # seconds

while True:
    success, img = cap.read()
    if not success:
        continue
    
    current_time = time.time()
    
    # Spawn new tiles
    if current_time - last_spawn_time > spawn_interval:
        tiles.append(Tile(w, h))
        last_spawn_time = current_time
    
    # Process hand detection
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)
    
    finger_x, finger_y = -1, -1
    
    if results.multi_hand_landmarks:
        for hand_lms in results.multi_hand_landmarks:
            index_tip = hand_lms.landmark[8]
            finger_x = int(index_tip.x * w)
            finger_y = int(index_tip.y * h)
            
            # Draw finger position
            cv2.circle(img, (finger_x, finger_y), 20, (0, 255, 0), -1)
    
    # Update and draw tiles
    for tile in tiles[:]:
        tile.update()
        tile.draw(img)
        
        # Check collision
        if finger_x != -1 and tile.active:
            if check_collision(finger_x, finger_y, tile):
                tile.active = False
                score += 1
                print(f"Hit! Score: {score}")
    
    # Remove inactive tiles
    tiles = [t for t in tiles if t.active and t.y < h]
    
    # Display score
    cv2.putText(img, f"Score: {score}", (10, 30),
               cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    
    cv2.imshow("Rhythm Game", img)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
```

---

## Phase 4: Polish & Resume Ready (Day 8-10)

### Enhancements to Add
1. **Multiple lanes** (like Guitar Hero with 4-5 columns)
2. **Audio feedback** using Pygame (`pip install pygame`)
3. **Combo system** (consecutive hits multiply score)
4. **Miss detection** (tiles that reach bottom without being hit)
5. **Difficulty progression** (tiles fall faster over time)

### How to Explain This on Your Resume

**Project Title:** AI-Powered Rhythm Game Using Computer Vision

**Technologies:** Python, OpenCV, MediaPipe, NumPy

**Description:**
- Developed a touchless rhythm game using real-time hand gesture recognition
- Implemented MediaPipe Hands for 21-point hand landmark detection at 30 FPS
- Designed collision detection algorithm between finger coordinates and falling tiles
- Built complete game loop with scoring, spawn mechanics, and difficulty scaling
- Optimized performance to maintain smooth gameplay on standard webcams

**Key Learnings:**
- Computer vision pipeline: frame capture → preprocessing → inference → post-processing
- Coordinate transformation from normalized to pixel space
- Real-time gesture classification using geometric thresholds
- Game state management and event-driven programming

---

## Next Steps

1. Run `step1_webcam.py` today to verify your setup works
2. Progress through each file sequentially
3. Once comfortable, combine everything into one polished game
4. Record a 30-second demo video showing gameplay
5. Add the project to GitHub with a clear README

Would you like me to create any of these files in your workspace so you can start coding immediately?
