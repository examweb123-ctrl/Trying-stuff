# Phase 1: Webcam Basics

## 🎯 Goal
Get your webcam working and display the video feed on your screen. This is the foundation for everything else.

## 📚 Concepts You'll Learn
1. **OpenCV**: The industry-standard library for computer vision.
2. **VideoCapture**: How to access hardware (your camera).
3. **Infinite Loops**: Games run in a continuous loop until you quit.
4. **Key Press Detection**: Listening for user input to stop the program.

## 🛠️ Step-by-Step Instructions

### Step 1: Install Dependencies
Open your terminal and run:
```bash
pip install opencv-python
```

### Step 2: Run the Code
Navigate to the project folder and run:
```bash
python phase1_webcam.py
```

### Step 3: What Should Happen
- A window named **"Phase 1: Webcam"** should pop up.
- You should see yourself (like a mirror).
- Press **'q'** on your keyboard to close the window.

## 🔍 Code Breakdown (Read this carefully!)

| Line | Code | Explanation |
|------|------|-------------|
| `import cv2` | Imports the OpenCV library. | Like importing a toolbox. |
| `cv2.VideoCapture(0)` | Connects to camera ID 0. | Usually your built-in laptop cam. |
| `cap.read()` | Grabs one single frame (image). | Returns `True/False` and the image data. |
| `cv2.imshow(...)` | Pops up a window with the image. | "Show Image". |
| `cv2.waitKey(1)` | Waits 1 millisecond for a key press. | If you wait longer, video looks laggy! |
| `cap.release()` | Turns off the camera. | Important cleanup so other apps can use it. |

## ✅ Success Criteria
- [ ] Window opens without crashing.
- [ ] Video is smooth (not slideshow-like).
- [ ] Pressing 'q' closes the app cleanly.
- [ ] You understand what `cap.read()` does.

## 🐛 Troubleshooting
- **Error: Could not open webcam**: Check if Zoom/Skype is using the camera. Close them and try again.
- **Window freezes**: Make sure `cv2.waitKey(1)` has the `1` inside. If it's `waitKey(0)`, it waits forever!

## 🧠 Interview Prep Question
**Q:** "Why do we need a `while True` loop here?"  
**A:** "Because video is a stream of images. We need to continuously grab new frames and update the display 30+ times a second to create the illusion of motion."

---
**Next Step:** Once this works, move to **Phase 2** where we will detect your hand landmarks!
