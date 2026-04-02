import sys
import cv2
import datetime
import subprocess

# Mediapipe setups
HAS_MEDIAPIPE = False
try:
    import mediapipe as mp
    from mediapipe.solutions import face_detection as mp_face_detection
    from mediapipe.solutions import drawing_utils as mp_drawing
    from mediapipe.solutions import face_mesh as mp_face_mesh
    
    # Initialize components if imports succeeded
    faceDetection = mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)
    HAS_MEDIAPIPE = True
except Exception as e:
    print(f"Warning: MediaPipe not fully functional ({e}). Proctoring might be limited.")
    class MockFaceDetection:
        def __init__(self, *args, **kwargs):
            self.detections = None
        def process(self, img):
            return self
    
    faceDetection = MockFaceDetection()
    mp_face_detection = type('obj', (object,), {'FaceDetection': MockFaceDetection})
    mp_drawing = None
    mp_face_mesh = type('obj', (object,), {'FaceMesh': lambda **kwargs: None})

# OpenCV Fallback Detector
opencv_face_detector = cv2.CascadeClassifier('Haarcascades/haarcascade_frontalface_default.xml')

# NumPy and other basic imports
import numpy as np
import time
import math
import random
import os
import json
import shutil
import threading
from multiprocessing import Process

# YOLO model for electronic devices
try:
    from ultralytics import YOLO
    model = YOLO("yolov8n.pt") # Smallest model for speed
    HAS_YOLO = True
except Exception as e:
    print(f"Warning: YOLO not functional ({e}). Device detection disabled.")
    model = None
    HAS_YOLO = False

# Face recognition fallback
try:
    import face_recognition
    HAS_FACE_RECOGNITION = True
except Exception:
    print("Warning: face_recognition not functional. Identity verification disabled.")
    HAS_FACE_RECOGNITION = False

# ----------------- PROCTORING CONSTANTS & STATE -----------------
FACE_ABSENT_THRESHOLD = 5.0  # seconds
EYE_GAZE_THRESHOLD = 0.15    # ratio
MOBILE_DEVICE_THRESHOLD = 0.5 # confidence

face_absent_start = None
resultId = None
last_eye_gaze_time = time.time()
window_switches = 0
suspicious_count = 0
is_proctoring_active = True
# ---------------------------------------------------------------
#All Related
Globalflag = False
Student_Name = ''
start_time = [0, 0, 0, 0, 0]
end_time = [0, 0, 0, 0, 0]
recorded_durations = []
prev_state = ['Verified Student appeared', "Forward", "Only one person is detected", "Stay in the Test", "No Electronic Device Detected"]
flag = [False, False, False, False, False]
capb= cv2.VideoCapture(0)
width= int(capb.get(cv2.CAP_PROP_FRAME_WIDTH))
height= int(capb.get(cv2.CAP_PROP_FRAME_HEIGHT))
capb.release()
capa = cv2.VideoCapture("test_V.mp4")
EDWidth=int(capa.get(cv2.CAP_PROP_FRAME_WIDTH))
EDHeight=int(capa.get(cv2.CAP_PROP_FRAME_HEIGHT))
capa.release()
video = [(str(random.randint(1,50000))+".mp4"), (str(random.randint(1,50000))+".mp4"), (str(random.randint(1,50000))+".mp4"), (str(random.randint(1,50000))+".mp4"), (str(random.randint(1,50000))+".mp4")]
writer = [cv2.VideoWriter(video[0], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height)), cv2.VideoWriter(video[1], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height)), cv2.VideoWriter(video[2], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height)), cv2.VideoWriter(video[3], cv2.VideoWriter_fourcc(*'mp4v'), 15, (1920, 1080)), cv2.VideoWriter(video[4], cv2.VideoWriter_fourcc(*'mp4v'), 20 , (EDWidth,EDHeight))]
#More than One Person Related - Already set up in Mediapipe setups block
# mpFaceDetection = mp.solutions.face_detection  # Detect the face
# mpDraw = mp.solutions.drawing_utils  # Draw the required Things for BBox
# faceDetection = mpFaceDetection.FaceDetection(0.75)# It has 0 to 1 (Change this to make it more detectable) Default is 0.5 and higher means more detection.
#Screen Related
shorcuts = []
active_window = None # Store the initial active window and its title
active_window_title = "Exam — Mozilla Firefox"
exam_window_title = active_window_title
#ED Related
my_file = open("utils/coco.txt", "r") # opening the file in read mode
data = my_file.read() # reading the file
class_list = data.split("\n") # replacing end splitting the text | when newline ('\n') is seen.
my_file.close()
detected_things = []
detection_colors = [] # Generate random colors for class list
for i in range(len(class_list)):
    r = random.randint(0, 255)
    g = random.randint(0, 255)
    b = random.randint(0, 255)
    detection_colors.append((b, g, r))
model = YOLO("yolov8n.pt", "v8") # load a pretrained YOLOv8n model
EDFlag = False

# ==================== Thread-safe Camera Manager ====================
# Solves the race condition where multiple threads call cap.read() simultaneously.
# One background thread reads frames; all consumers get copies via get_frame().
class CameraManager:
    def __init__(self):
        self._cap = None
        self._frame = None
        self._lock = threading.Lock()
        self._running = False
        self._thread = None

    def start(self, camera_index=0):
        """Open camera and start background reader thread."""
        with self._lock:
            if self._running:
                return  # Already running
            self._cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
            if not self._cap.isOpened():
                print("ERROR: Could not open camera")
                return
            self._running = True
            self._thread = threading.Thread(target=self._reader_loop, daemon=True)
            self._thread.start()
            print(f"CameraManager started on camera {camera_index}")

    def _reader_loop(self):
        """Continuously read frames from the camera."""
        while self._running:
            if self._cap is None or not self._cap.isOpened():
                time.sleep(0.1)
                continue
            success, frame = self._cap.read()
            if success and frame is not None:
                with self._lock:
                    self._frame = frame
            else:
                time.sleep(0.01)

    def get_frame(self):
        """Get a copy of the latest frame. Thread-safe."""
        with self._lock:
            if self._frame is not None:
                return True, self._frame.copy()
            return False, None

    def isOpened(self):
        with self._lock:
            return self._cap is not None and self._cap.isOpened()

    def release(self):
        """Stop reading and release the camera."""
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        with self._lock:
            if self._cap is not None:
                self._cap.release()
            self._cap = None
            self._frame = None
        print("CameraManager released")

    def read(self):
        """Compatibility shim — same as get_frame()."""
        return self.get_frame()

camera_manager = CameraManager()

# Legacy alias for backward compatibility
cap = camera_manager

#Database and Files Related
# function to add data to JSON
def write_json(new_data, filename='violation.json'):
    with open(filename,'r+') as file:
        # First we load existing data into a dict.
        file_data = json.load(file)
        # Join new_data with file_data inside emp_details
        file_data.append(new_data)
        # Sets file's current position at offset.
        file.seek(0)
        # convert back to json.
        json.dump(file_data, file, indent = 4)

#Function to move the files to the Output Folders
def move_file_to_output_folder(file_name,folder_name='OutputVideos'):
    # Get the current working directory (project folder)
    current_directory = os.getcwd()
    # Define the paths for the source file and destination folder
    source_path = os.path.join(current_directory, file_name)
    destination_path = os.path.join(current_directory, 'static', folder_name, file_name)
    try:
        # Use 'shutil.move' to move the file to the destination folder
        shutil.move(source_path, destination_path)
        print('Your video is moved to'+folder_name)
    except FileNotFoundError:
        print(f"Error: File '{file_name}' not found in the project folder.")
    except shutil.Error as e:
        print(f"Error: Failed to move the file. {e}")

#Function to reduce video file's data rate to 100 kbps
def reduceBitRate (input_file,output_file):
   target_bitrate = "1000k"  # Set your desired target bitrate here
   # Specify the full path to the FFmpeg executable
   ffmpeg_path = "ffmpeg"  # Assumes ffmpeg is in system PATH
   # Run FFmpeg command to lower the bitrate
   command = [
      ffmpeg_path,
      "-i", input_file,
      "-b:v", target_bitrate,
      "-c:v", "libx264",
      "-c:a", "aac",
      "-strict", "experimental",
      "-b:a", "192k",
      output_file
   ]
   subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
   print("Bitrate conversion completed.")

#Recordings related
#Recording Function for Face Verification
def faceDetectionRecording(img, text):
    global start_time, end_time, recorded_durations, prev_state, flag, writer, width, height
    print("Running FaceDetection Recording Function")
    print(text)
    if text != 'Verified Student appeared' and prev_state[0] == 'Verified Student appeared':
        start_time[0] = time.time()
        for _ in range(2):
            writer[0].write(img)
    elif text != 'Verified Student appeared' and str(text) == prev_state[0] and (time.time() - start_time[0]) > 3:
        flag[0] = True
        for _ in range(2):
            writer[0].write(img)
    elif text != 'Verified Student appeared' and str(text) == prev_state[0] and (time.time() - start_time[0]) <= 3:
        flag[0] = False
        for _ in range(2):
            writer[0].write(img)
    else:
        if prev_state[0] != "Verified Student appeared":
            writer[0].release()
            end_time[0] = time.time()
            duration = math.ceil((end_time[0] - start_time[0]) / 3)
            outputVideo = 'FDViolation' + video[0]
            FDViolation = {
                "Name": prev_state[0],
                "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time[0])),
                "Duration": str(duration) + " seconds",
                "Mark": math.floor(2 * duration),
                "Link": outputVideo,
                "RId": get_resultId()
            }
            if flag[0]:
                recorded_durations.append(FDViolation)
                write_json(FDViolation)
                reduceBitRate(video[0], outputVideo)
                move_file_to_output_folder(outputVideo)
            os.remove(video[0])
            print(recorded_durations)
            video[0] = str(random.randint(1, 50000)) + ".mp4"
            writer[0] = cv2.VideoWriter(video[0], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width, height))
            flag[0] = False
    prev_state[0] = text

#Recording Function for Head Movement Detection
def Head_record_duration(text,img):
    global start_time, end_time, recorded_durations, prev_state, flag,writer, width, height
    print("Running HeadMovement Recording Function")
    print(text)
    if text != "Forward":
        if str(text) != prev_state[1] and prev_state[1] == "Forward":
            start_time[1] = time.time()
            for _ in range(2):
                writer[1].write(img)
        elif str(text) != prev_state[1] and prev_state[1] != "Forward":
            writer[1].release()
            end_time[1] = time.time()
            duration = math.ceil((end_time[1] - start_time[1])/7)
            outputVideo = 'HeadViolation' + video[1]
            HeadViolation = {
                "Name": prev_state[1],
                "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time[1])),
                "Duration": str(duration) + " seconds",
                "Mark": duration,
                "Link": outputVideo,
                "RId": get_resultId()
            }
            if flag[1]:
                recorded_durations.append(HeadViolation)
                write_json(HeadViolation)
                reduceBitRate(video[1], outputVideo)
                move_file_to_output_folder(outputVideo)
            os.remove(video[1])
            print(recorded_durations)
            start_time[1] = time.time()
            video[1] = str(random.randint(1, 50000)) + ".mp4"
            writer[1] = cv2.VideoWriter(video[1], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height))
            flag[1] = False
        elif str(text) == prev_state[1] and (time.time() - start_time[1]) > 3:
            flag[1] = True
            for _ in range(2):
                writer[1].write(img)
        elif str(text) == prev_state[1] and (time.time() - start_time[1]) <= 3:
            flag[1] = False
            for _ in range(2):
                writer[1].write(img)
        prev_state[1] = text
    else:
        if prev_state[1] != "Forward":
            writer[1].release()
            end_time[1] = time.time()
            duration = math.ceil((end_time[1] - start_time[1])/7)
            outputVideo = 'HeadViolation' + video[1]
            HeadViolation = {
                "Name": prev_state[1],
                "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time[1])),
                "Duration": str(duration) + " seconds",
                "Mark": duration,
                "Link": outputVideo,
                "RId": get_resultId()
            }
            if flag[1]:
                recorded_durations.append(HeadViolation)
                write_json(HeadViolation)
                reduceBitRate(video[1], outputVideo)
                move_file_to_output_folder(outputVideo)
            os.remove(video[1])
            print(recorded_durations)
            video[1] = str(random.randint(1, 50000)) + ".mp4"
            writer[1] = cv2.VideoWriter(video[1], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height))
            flag[1] = False
        prev_state[1] = text

#Recording Function for More than one person Detection
def MTOP_record_duration(text, img):
    global start_time, end_time, recorded_durations, prev_state, flag, writer, width, height
    print("Running MTOP Recording Function")
    print(text)
    if text != 'Only one person is detected' and prev_state[2] == 'Only one person is detected':
        start_time[2] = time.time()
        for _ in range(2):
            writer[2].write(img)
    elif text != 'Only one person is detected' and str(text) == prev_state[2] and (time.time() - start_time[2]) > 3:
        flag[2] = True
        for _ in range(2):
            writer[2].write(img)
    elif text != 'Only one person is detected' and str(text) == prev_state[2] and (time.time() - start_time[2]) <= 3:
        flag[2] = False
        for _ in range(2):
            writer[2].write(img)
    else:
        if prev_state[2] != "Only one person is detected":
            writer[2].release()
            end_time[2] = time.time()
            duration = math.ceil((end_time[2] - start_time[2])/3)
            outputVideo = 'MTOPViolation' + video[2]
            MTOPViolation = {
                "Name": prev_state[2],
                "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time[2])),
                "Duration": str(duration) + " seconds",
                "Mark": math.floor(1.5 * duration),
                "Link": outputVideo,
                "RId": get_resultId()
            }
            if flag[2]:
                recorded_durations.append(MTOPViolation)
                write_json(MTOPViolation)
                reduceBitRate(video[2], outputVideo)
                move_file_to_output_folder(outputVideo)
            os.remove(video[2])
            print(recorded_durations)
            video[2] = str(random.randint(1, 50000)) + ".mp4"
            writer[2] = cv2.VideoWriter(video[2], cv2.VideoWriter_fourcc(*'mp4v'), 20, (width,height))
            flag[2] = False
    prev_state[2] = text


#Recording Function for Electronic Devices Detection
def EDD_record_duration(text, img):
    global start_time, end_time, prev_state, flag, writer,recorded_Images,EDD_Duration, video, EDWidth, EDHeight
    print(text)
    if text == "Electronic Device Detected" and prev_state[4] == "No Electronic Device Detected":
        start_time[4] = time.time()
        for _ in range(2):
            writer[4].write(img)
    elif text == "Electronic Device Detected" and str(text) == prev_state[4] and (time.time() - start_time[4]) > 0:
        flag[4] = True
        for _ in range(2):
            writer[4].write(img)
    elif text == "Electronic Device Detected" and str(text) == prev_state[4] and (time.time() - start_time[4]) <= 0:
        flag[4] = False
        for _ in range(2):
            writer[4].write(img)
    else:
        if prev_state[4] == "Electronic Device Detected":
            writer[4].release()
            end_time[4] = time.time()
            duration = math.ceil((end_time[4] - start_time[4])/10)
            outputVideo = 'EDViolation' + video[4]
            EDViolation = {
                "Name": prev_state[4],
                "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time[4])),
                "Duration": str(duration) + " seconds",
                "Mark": math.floor(1.5 * duration),
                "Link": outputVideo,
                "RId": get_resultId()
            }
            if flag[4]:
                write_json(EDViolation)
                reduceBitRate(video[4], outputVideo)
                move_file_to_output_folder(outputVideo)
            os.remove(video[4])
            video[4]= str(random.randint(1, 50000)) + ".mp4"
            writer[4] = cv2.VideoWriter(video[4], cv2.VideoWriter_fourcc(*'mp4v'), 10 , (EDWidth,EDHeight))
            flag[4] = False
    prev_state[4] = text

#system Related
def deleteTrashVideos():
    global video
    video_folder = os.getcwd()
    # Iterate through files in the folder
    for filename in os.listdir(video_folder):
        if filename.lower().endswith('.mp4'):
            try:
                os.remove(filename)
            except OSError:
                pass

#Models Related
#One: Face Detection Function
def face_confidence(face_distance, face_match_threshold=0.6):
    range = (1.0 - face_match_threshold)
    linear_val = (1.0 - face_distance) / (range * 2.0)

    if face_distance > face_match_threshold:
        return str(round(linear_val * 100, 2)) + '%'
    else:
        value = (linear_val + ((1.0 - linear_val) * math.pow((linear_val - 0.5) * 2, 0.2))) * 100
        return str(round(value, 2)) + '%'

class FaceRecognition:
    face_locations = []
    face_encodings = []
    face_names = []
    known_face_encodings = []
    known_face_names = []
    process_current_frame = True

    def __init__(self):
        self.encode_faces()

    def encode_faces(self):
        for image in os.listdir('static/Profiles'):
            face_image = face_recognition.load_image_file(f"static/Profiles/{image}")
            encodings = face_recognition.face_encodings(face_image)
            if encodings:
                face_encoding = encodings[0]
                self.known_face_encodings.append(face_encoding)
                self.known_face_names.append(image)
        print(self.known_face_names)

    def run_recognition(self):
        global Globalflag
        print(f'Face Detection Flag is {Globalflag}')
        text = ""
        # Wait for camera to be ready instead of killing the server
        while Globalflag and not cap.isOpened():
            time.sleep(0.5)
            print('Waiting for camera in face recognition...')

        while Globalflag:
            ret, frame = cap.read()
            if not ret or frame is None:
                time.sleep(0.1)
                continue
            text = "Verified Student disappeared"
            print("Running Face Verification Function")
            # Only process every other frame of video to save time
            if self.process_current_frame:
                # Resize frame of video to 1/4 size for faster face recognition processing
                small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)

                # Convert the image from BGR color (which OpenCV uses) to RGB color (which face_recognition uses)
                #rgb_small_frame = small_frame[:, :, ::-1]
                rgb_small_frame = np.ascontiguousarray(small_frame[:, :, ::-1])

                # Find all the faces and face encodings in the current frame of video
                self.face_locations = face_recognition.face_locations(rgb_small_frame)
                self.face_encodings = face_recognition.face_encodings(rgb_small_frame, self.face_locations)

                self.face_names = []
                for face_encoding in self.face_encodings:
                    # See if the face is a match for the known face(s)
                    matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
                    name = "Unknown"
                    confidence = '???'

                    # Calculate the shortest distance to face
                    face_distances = face_recognition.face_distance(self.known_face_encodings, face_encoding)

                    best_match_index = np.argmin(face_distances)
                    if matches[best_match_index]:
                        tempname = str(self.known_face_names[best_match_index]).split('_')[0]
                        tempconfidence = face_confidence(face_distances[best_match_index])
                        if tempname == Student_Name and float(tempconfidence[:-1]) >= 84:
                            name = tempname
                            confidence = tempconfidence

                    self.face_names.append(f'{name} ({confidence})')

            self.process_current_frame = not self.process_current_frame

            # Display the results
            for (top, right, bottom, left), name in zip(self.face_locations, self.face_names):
                # Scale back up face locations since the frame we detected in was scaled to 1/4 size
                top *= 4
                right *= 4
                bottom *= 4
                left *= 4
                if "Unknown" not in name:
                    # Create the frame with the name
                    text = "Verified Student appeared"
                cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 255), 2)
                cv2.rectangle(frame, (left, bottom - 35), (right, bottom), (0, 0, 255), cv2.FILLED)
                cv2.putText(frame, name, (left + 6, bottom - 6), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)

            # Display the resulting image
           # cv2.imshow('Face Recognition', frame)
            # print(text)
            
            # Strict Absence logic
            global face_absent_start
            if text == "Verified Student disappeared":
                if face_absent_start is None:
                    face_absent_start = time.time()
                elif (time.time() - face_absent_start) > 10:
                    # Major violation for being gone too long
                    absenceViolation = {
                        "Name": "Prolonged Student Absence (>10s)",
                        "Time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                        "Duration": "N/A",
                        "Mark": 10,
                        "Link": "",
                        "RId": get_resultId()
                    }
                    write_json(absenceViolation)
                    # Reset timer to avoid spamming every frame, but it will trigger again in 10s if still gone
                    face_absent_start = time.time()
            else:
                face_absent_start = None

            faceDetectionRecording(frame, text)
            # Hit 'q' on the keyboard to quit!

#Second: Head Movement Detection Function
def headMovmentDetection(image, face_mesh):
    print("Running HeadMovement Function")
    # Flip the image horizontally for a later selfie-view display
    # Also convert the color space from BGR to RGB
    image = cv2.cvtColor(cv2.flip(image, 1), cv2.COLOR_BGR2RGB)

    # To improve performance
    image.flags.writeable = False

    # Get the result
    if face_mesh:
        results = face_mesh.process(image)
    else:
        results = type('obj', (object,), {'multi_face_landmarks': None})

    # To improve performance
    image.flags.writeable = True

    # Convert the color space from RGB to BGR
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

    img_h, img_w, img_c = image.shape
    face_3d = []
    face_2d = []

    if results.multi_face_landmarks:
        for face_landmarks in results.multi_face_landmarks:
            for idx, lm in enumerate(face_landmarks.landmark):
                if idx == 33 or idx == 263 or idx == 1 or idx == 61 or idx == 291 or idx == 199:
                    if idx == 1:
                        nose_2d = (lm.x * img_w, lm.y * img_h)
                        nose_3d = (lm.x * img_w, lm.y * img_h, lm.z * 8000)

                    x, y = int(lm.x * img_w), int(lm.y * img_h)

                    # Get the 2D Coordinates
                    face_2d.append([x, y])

                    # Get the 3D Coordinates
                    face_3d.append([x, y, lm.z])

                    # Convert it to the NumPy array
            face_2d = np.array(face_2d, dtype=np.float64)

            # Convert it to the NumPy array
            face_3d = np.array(face_3d, dtype=np.float64)

            # The camera matrix
            focal_length = 1 * img_w

            cam_matrix = np.array([[focal_length, 0, img_h / 2],
                                   [0, focal_length, img_w / 2],
                                   [0, 0, 1]])

            # The Distance Matrix
            dist_matrix = np.zeros((4, 1), dtype=np.float64)
            
            success, rot_vec, trans_vec = cv2.solvePnP(face_3d, face_2d, cam_matrix, dist_matrix)

            # Get rotational matrix
            rmat, jac = cv2.Rodrigues(rot_vec)

            # Get angles
            angles, mtxR, mtxQ, Qx, Qy, Qz = cv2.RQDecomp3x3(rmat)

            # Get the y rotation degree
            x = angles[0] * 360
            y = angles[1] * 360
            # print(y)
            textHead = ''
            # See where the user's head tilting
            if y < -10:
                textHead = "Looking Left"
            elif y > 15:
                textHead = "Looking Right"
            elif x < -8:
                textHead = "Looking Down"
            elif x > 15:
                textHead = "Looking Up"
            else:
                textHead = "Forward"
            # Add the text on the image
            cv2.putText(image, textHead, (20, 20), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            Head_record_duration(textHead, image)


#Third : More than one person Detection Function
def MTOP_Detection(img):
    print("Running MTOP Function")
    textMTOP = ''
    
    if HAS_MEDIAPIPE:
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = faceDetection.process(imgRGB)
        if results.detections:
            for id, detection in enumerate(results.detections):
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, ic = img.shape
                bbox = int(bboxC.xmin * iw), int(bboxC.ymin * ih), \
                    int(bboxC.width * iw), int(bboxC.height * ih)
                cv2.rectangle(img, bbox, (255, 0, 255), 2)
            if id > 0:
                textMTOP = "More than one person is detected."
            else:
                textMTOP = "Only one person is detected"
        else:
            textMTOP="Only one person is detected"
    else:
        # OpenCV Fallback
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = opencv_face_detector.detectMultiScale(gray, 1.3, 5)
        for (x, y, w, h) in faces:
            cv2.rectangle(img, (x, y), (x+w, y+h), (255, 0, 255), 2)
        
        if len(faces) > 1:
            textMTOP = "More than one person is detected."
        else:
            textMTOP = "Only one person is detected"
            
    MTOP_record_duration(textMTOP, img)
    print(textMTOP)

#Fifth : Electronic Devices Detection Function
def electronicDevicesDetection(frame):
    global model, EDFlag
    # Predict on image
    detect_params = model.predict(source=[frame], conf=0.45, save=False)
    # Convert tensor array to numpy
    DP = detect_params[0].numpy()
    for result in detect_params:  # iterate results
        boxes = result.boxes.cpu().numpy()  # get boxes on cpu in numpy
        for box in boxes:  # iterate boxes
            r = box.xyxy[0].astype(int)  # get corner points as int
            detected_obj = result.names[int(box.cls[0])]
            # Stricter: added 'book' to the forbidden list directly
            if detected_obj in ['cell phone', 'remote', 'laptop', 'book']: 
                EDFlag = True
    textED = ''
    # Display the resulting frame
    if EDFlag:
        textED = 'Electronic Device Detected'
    else:
        textED = "No Electronic Device Detected"
    EDD_record_duration(textED, frame)
    # print(textED) # Reduce console noise
    EDFlag = False


def cheat_Detection1():
    deleteTrashVideos()
    global Globalflag
    print(f'CD1 Flag is {Globalflag}')
    
    face_mesh = None
    if HAS_MEDIAPIPE:
        try:
            face_mesh = mp_face_mesh.FaceMesh(min_detection_confidence=0.5, min_tracking_confidence=0.5)
        except Exception as e:
            print(f"Error initializing FaceMesh: {e}")
            
    print(f'CD1 Flag is {Globalflag}')
    while Globalflag:
        success, image = cap.read()
        if success and image is not None:
            headMovmentDetection(image, face_mesh)
        else:
            time.sleep(0.1)
    deleteTrashVideos()

def cheat_Detection2():
    global Globalflag, shorcuts
    print(f'CD2 Flag is {Globalflag}')

    deleteTrashVideos()
    while Globalflag:
        success, image = cap.read()
        if success and image is not None:
            image1 = image.copy()
            image2 = image.copy()
            MTOP_Detection(image1)
            electronicDevicesDetection(image2) # FIX: Integrated EDD
        else:
            time.sleep(0.1) # Prevent CPU spinning if camera fails briefly
    deleteTrashVideos()

#Query Related
#Function to give the next resut id
def get_resultId():
    try:
        with open('result.json','r+') as file:
            # First we load existing data into a dict.
            file_data = json.load(file)
            if not file_data:
                return 1
            #sort json by ID
            file_data.sort(key=lambda x: x["Id"])
            return file_data[-1]['Id']+1
    except (FileNotFoundError, json.JSONDecodeError):
        return 1

#Function to give the trust score
def get_TrustScore(Rid):
    with open('violation.json', 'r+') as file:
        # First we load existing data into a dict.
        file_data = json.load(file)
        filtered_data = [item for item in file_data if item["RId"] == Rid]
        total_mark = sum(item["Mark"] for item in filtered_data)
        return total_mark

#Function to give all results
def getResults():
    with open('result.json', 'r+') as file:
        # First we load existing data into a dict.
        result_data = json.load(file)
        return result_data

#Function to give result details
def getResultDetails(rid):
    with open('result.json', 'r+') as file:
        # First we load existing data into a dict.
        result_data = json.load(file)
        filtered_result = [item for item in result_data if item["Id"] == int(rid)]
    with open('violation.json', 'r+') as file:
        # First we load existing data into a dict.
        violation_data = json.load(file)
        filtered_violations = [item for item in violation_data if item["RId"] == int(rid)]
    resultDetails = {
            "Result": filtered_result,
            "Violation": filtered_violations
        }
    return resultDetails


fr = FaceRecognition()
