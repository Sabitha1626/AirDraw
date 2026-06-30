import cv2
import numpy as np
import mediapipe as mp
import time
import os
from datetime import datetime
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# ==========================================================
# 1. INITIALIZATION & SETUP
# ==========================================================

# Configure Hand Tracking using Tasks API
# This is the modern way to use MediaPipe, compatible with Python 3.14
model_path = 'hand_landmarker.task'
base_options = python.BaseOptions(model_asset_path=model_path)
options = vision.HandLandmarkerOptions(
    base_options=base_options,
    num_hands=1,
    min_hand_detection_confidence=0.8,
    min_hand_presence_confidence=0.5,
    min_tracking_confidence=0.5
)
detector = vision.HandLandmarker.create_from_options(options)

# Webcam Setup
cap = cv2.VideoCapture(0)
cap.set(3, 1280) # Set width to 1280
cap.set(4, 720)  # Set height to 720

# Create a blank black canvas for drawing
canvas = np.zeros((720, 1280, 3), np.uint8)

# Constants & Variables
brush_thickness = 15
eraser_thickness = 100
draw_color = (255, 0, 255) # Default color: Pink
px, py = 0, 0 # Previous X and Y

# Video Recording Setup
fourcc = cv2.VideoWriter_fourcc(*'XVID')
out = None
is_recording = False

# ==========================================================
# 2. UTILITY FUNCTIONS
# ==========================================================

def get_fingers_up(landmarks):
    """
    Checks which fingers are currently up.
    landmarks is a list of normalized landmark objects.
    """
    fingers = []
    tip_ids = [4, 8, 12, 16, 20]
    
    # Thumb
    if landmarks[tip_ids[0]].x < landmarks[tip_ids[0] - 1].x:
        fingers.append(1)
    else:
        fingers.append(0)
        
    # Other 4 fingers
    for i in range(1, 5):
        if landmarks[tip_ids[i]].y < landmarks[tip_ids[i] - 2].y:
            fingers.append(1)
        else:
            fingers.append(0)
            
    return fingers

# ==========================================================
# 3. MAIN LOOP
# ==========================================================

while True:
    success, frame = cap.read()
    if not success:
        break
        
    frame = cv2.flip(frame, 1)
    
    # Convert frame to MediaPipe Image object
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    
    # Detect landmarks
    # Note: Tasks API uses detect() instead of process()
    detection_result = detector.detect(mp_image)
    
    if detection_result.hand_landmarks:
        # Get the first hand detected
        hand_lms = detection_result.hand_landmarks[0]
        
        # Convert normalized coordinates to pixels
        h, w, c = frame.shape
        ix, iy = int(hand_lms[8].x * w), int(hand_lms[8].y * h) # Index
        mx, my = int(hand_lms[12].x * w), int(hand_lms[12].y * h) # Middle
        
        fingers = get_fingers_up(hand_lms)
        
        # GESTURE LOGIC
        # MODE 1: Selection (Index + Middle UP)
        if fingers[1] == 1 and fingers[2] == 1:
            px, py = 0, 0
            if iy < 125:
                if 250 < ix < 450: draw_color = (255, 0, 255)
                elif 550 < ix < 750: draw_color = (255, 0, 0)
                elif 850 < ix < 1050: draw_color = (0, 255, 0)
                elif 1100 < ix < 1250: canvas = np.zeros((720, 1280, 3), np.uint8)
            cv2.circle(frame, (ix, iy), 15, draw_color, cv2.FILLED)
            cv2.putText(frame, "Selection Mode", (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # MODE 2: Drawing (ONLY Index UP)
        elif fingers[1] == 1 and fingers[2] == 0:
            cv2.circle(frame, (ix, iy), 15, draw_color, cv2.FILLED)
            if px == 0 and py == 0: px, py = ix, iy
            
            if draw_color == (0, 0, 0):
                cv2.line(canvas, (px, py), (ix, iy), draw_color, eraser_thickness)
            else:
                cv2.line(canvas, (px, py), (ix, iy), draw_color, brush_thickness)
            px, py = ix, iy
            cv2.putText(frame, "Drawing Mode", (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
            
        # MODE 3: Stop
        elif all(f == 0 for f in fingers):
            px, py = 0, 0
            cv2.putText(frame, "Stopped", (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

    # UI & MERGING (Same as before)
    img_gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(img_gray, 20, 255, cv2.THRESH_BINARY_INV)
    mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
    frame = cv2.bitwise_and(frame, mask_bgr)
    frame = cv2.bitwise_or(frame, canvas)

    # Draw UI
    cv2.rectangle(frame, (0, 0), (1280, 125), (50, 50, 50), cv2.FILLED)
    cv2.rectangle(frame, (250, 10), (450, 110), (255, 0, 255), cv2.FILLED)
    cv2.rectangle(frame, (550, 10), (750, 110), (255, 0, 0), cv2.FILLED)
    cv2.rectangle(frame, (850, 10), (1050, 110), (0, 255, 0), cv2.FILLED)
    cv2.rectangle(frame, (1100, 10), (1250, 110), (255, 255, 255), cv2.FILLED)
    cv2.putText(frame, "CLEAR", (1120, 65), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 3)

    if is_recording:
        out.write(frame)
        cv2.circle(frame, (1230, 150), 15, (0, 0, 255), cv2.FILLED)

    cv2.imshow("Air Drawing (Tasks API)", frame)
    
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'): break
    elif key == ord('s'):
        cv2.imwrite(f"drawing_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png", canvas)
    elif key == ord('r'):
        if not is_recording:
            out = cv2.VideoWriter(f'recording_{datetime.now().strftime("%Y%m%d_%H%M%S")}.avi', fourcc, 20.0, (1280, 720))
            is_recording = True
        else:
            is_recording = False; out.release()

cap.release()
if out: out.release()
cv2.destroyAllWindows()
