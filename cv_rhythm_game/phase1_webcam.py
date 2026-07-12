"""
PHASE 1: Webcam Basics
Goal: Open your camera and display the video feed in a window.
Concepts: OpenCV, VideoCapture, infinite loops, key presses.
"""

import cv2

# 1. Initialize the webcam (0 is usually the default camera)
cap = cv2.VideoCapture(0)

# Check if camera opened successfully
if not cap.isOpened():
    print("Error: Could not open webcam.")
    exit()

print("Camera started! Press 'q' to quit.")

while True:
    # 2. Read frame-by-frame from the camera
    # ret: Boolean (True if frame read successfully)
    # frame: The actual image data (numpy array)
    ret, frame = cap.read()
    
    if not ret:
        print("Error: Failed to grab frame.")
        break

    # 3. Display the frame in a window named "Phase 1: Webcam"
    cv2.imshow('Phase 1: Webcam', frame)

    # 4. Wait for 1ms and check for key press
    # ord('q') converts the character 'q' to its ASCII value
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# 5. Cleanup: Release camera and close windows
cap.release()
cv2.destroyAllWindows()
print("Webcam released. Phase 1 complete!")
