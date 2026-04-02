import math
import datetime
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, request, jsonify, session,redirect,url_for,Response,flash
import os
try:
    from flask_mysqldb import MySQL
except ImportError:
    print("Flask-MySQLdb not found. Mocking MySQL.")
    class MySQL:
        def __init__(self, app=None): self.connection = self
        def cursor(self): pass
        def commit(self): pass
        def close(self): pass
import json
import io
import numpy as np
from enum import Enum
import warnings
import threading
import utils
import random
import time
try:
    import cv2
except ImportError:
    print("OpenCV not found. Mocking cv2.")
    class MockCv2:
        def VideoCapture(self, *args, **kwargs): return self
        def read(self): return True, np.zeros((480, 640, 3), dtype=np.uint8)
        def release(self): pass
        def isOpened(self): return True
        def imencode(self, ext, img): return True, np.array([0])
        def rectangle(self, *args, **kwargs): pass
        def CascadeClassifier(self, *args): return self
        def detectMultiScale(self, *args, **kwargs): return []
        def imwrite(self, *args, **kwargs): pass
        CAP_DSHOW = 0
    cv2 = MockCv2()



#variables
studentInfo=None
camera=None
profileName=None

#Flak's Application Confguration
warnings.filterwarnings("ignore")
app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = 'xyz'
# app.config["MONGO_URI"] = "mongodb://localhost:27017/"
os.path.dirname("../templates")

#Flak's Database Configuration
# Database Configuration with SQLite Fallback
try:
    app.config['MYSQL_HOST'] = 'localhost'
    app.config['MYSQL_USER'] = 'root'
    app.config['MYSQL_PASSWORD'] = 'gj-22jindal'
    app.config['MYSQL_DB'] = 'examproctordb'
    app.config['MYSQL_PORT'] = 3307
    mysql = MySQL(app)
    # Test connection
    with app.app_context():
        cur = mysql.connection.cursor()
        cur.close()
    DB_TYPE = 'MYSQL'
except Exception as e:
    print(f"MySQL Connection failed: {e}. Falling back to SQLite.")
    import sqlite3
    DB_TYPE = 'SQLITE'
    app.config['SQLITE_DB'] = 'proctor.db'

    def get_sqlite_conn():
        conn = sqlite3.connect(app.config['SQLITE_DB'])
        conn.row_factory = sqlite3.Row
        return conn

    # Initialize SQLite tables if needed
    conn = sqlite3.connect('proctor.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Name TEXT NOT NULL,
            Email TEXT NOT NULL UNIQUE,
            Password TEXT NOT NULL,
            Role TEXT NOT NULL
        )
    """)
    # Seed admin if needed
    cursor.execute("SELECT * FROM students WHERE Email='admin@test.com'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO students (Name, Email, Password, Role) VALUES (?, ?, ?, ?)", 
                       ('Admin', 'admin@test.com', 'admin123', 'ADMIN'))
    conn.commit()
    conn.close()

# Helper to get DB cursor (abstracted for both DBs)
def get_db_cursor():
    if DB_TYPE == 'MYSQL':
        return mysql.connection.cursor(), mysql.connection
    else:
        conn = sqlite3.connect('proctor.db')
        return conn.cursor(), conn

executor = ThreadPoolExecutor(max_workers=4)  # Adjust the number of workers as needed

#Function to show face detection's Rectangle in Face Input Page
def capture_by_frames():
    """Stream camera frames as MJPEG via CameraManager."""
    while True:
        if not utils.camera_manager.isOpened():
            time.sleep(0.1)
            continue
        success, frame = utils.camera_manager.get_frame()
        if not success or frame is None:
            time.sleep(0.05)
            continue
        try:
            detector = cv2.CascadeClassifier('Haarcascades/haarcascade_frontalface_default.xml')
            faces = detector.detectMultiScale(frame, 1.2, 6)
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 3)
        except Exception:
            pass
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

#Function to run Cheat Detection when we start run the Application
@app.before_request
def start_loop():
    # task1 = executor.submit(utils.cheat_Detection2)
    # task2 = executor.submit(utils.cheat_Detection1)
    # task3 = executor.submit(utils.fr.run_recognition)
    # task4 = executor.submit(utils.a.record)
    pass


#Login Related
@app.route('/')
def main():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    global studentInfo
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        cursor, conn = get_db_cursor()
        query = "SELECT * FROM students where Email=%s and Password=%s" if DB_TYPE == 'MYSQL' else "SELECT * FROM students where Email=? and Password=?"
        cursor.execute(query, (username, password))
        data = cursor.fetchone()
        if data is None:
            flash('Your Email or Password is incorrect, try again.', category='error')
            return redirect(url_for('main'))
        else:
            id, name, email, password, role = data
            studentInfo = {"Id": id, "Name": name, "Email": email, "Password": password}
            if role == 'STUDENT':
                utils.Student_Name = name
                return redirect(url_for('rules'))
            else:
                return redirect(url_for('adminStudents'))

@app.route('/logout')
def logout():
    return render_template('login.html')

#Student Related
@app.route('/rules')
def rules():
    return render_template('ExamRules.html')

@app.route('/faceInput')
def faceInput():
    return render_template('ExamFaceInput.html')

@app.route('/video_capture')
def video_capture():
    return Response(capture_by_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/saveFaceInput')
def saveFaceInput():
    global profileName
    if studentInfo is None:
        flash('Session lost. Please login again.', category='error')
        return redirect(url_for('main'))

    # Release managed camera if running so we get exclusive access
    utils.camera_manager.release()
    time.sleep(0.3)

    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        flash('Could not open camera.', category='error')
        return redirect(url_for('faceInput'))

    success, frame = cam.read()
    if not success or frame is None:
        cam.release()
        flash('Failed to capture frame from camera.', category='error')
        return redirect(url_for('faceInput'))

    try:
        current_id = utils.get_resultId()
        profileName = f"{studentInfo['Name']}_{current_id:03}" + "Profile.jpg"
        cv2.imwrite(profileName, frame)
        utils.move_file_to_output_folder(profileName, 'Profiles')
    except Exception as e:
        print(f"Error saving face input: {e}")
        cam.release()
        flash('Error saving face data.', category='error')
        return redirect(url_for('faceInput'))

    cam.release()
    return redirect(url_for('confirmFaceInput'))

@app.route('/confirmFaceInput')
def confirmFaceInput():
    profile = profileName
    utils.fr.encode_faces()
    return render_template('ExamConfirmFaceInput.html', profile = profile)

@app.route('/systemCheck')
def systemCheck():
    return render_template('ExamSystemCheck.html')

@app.route('/systemCheck', methods=["POST"])
def systemCheckRoute():
    if request.method == 'POST':
        examData = request.json
        output = 'exam'
        if 'Not available' in examData['input'].split(';'): output = 'systemCheckError'
    return jsonify({"output": output})

@app.route('/systemCheckError')
def systemCheckError():
    return render_template('ExamSystemCheckError.html')

@app.route('/exam', methods=['GET'])
def exam():
    global studentInfo
    if studentInfo is None:
        return redirect(url_for('main'))

    # Start proctoring — use CameraManager
    utils.Globalflag = True
    utils.camera_manager.start(0)
    
    # Start detection threads
    executor.submit(utils.cheat_Detection1)
    executor.submit(utils.cheat_Detection2)
    executor.submit(utils.fr.run_recognition)
    
    return render_template('Exam.html')

@app.route('/get_violations')
def get_violations():
    # Fetch violations for the current session (RId)
    rid = utils.get_resultId()
    try:
        with open('violation.json', 'r') as f:
            all_violations = json.load(f)
        
        # Get only violations for the upcoming result (current ID)
        current_violations = [v for v in all_violations if v.get('RId') == rid]
        total_marks = sum(v.get('Mark', 0) for v in current_violations)
        
        return jsonify({
            "violations": current_violations,
            "total_marks": total_marks,
            "terminated": total_marks > 50
        })
    except:
        return jsonify({"violations": [], "total_marks": 0, "terminated": False})

@app.route('/exam', methods=["POST"])
def examAction():
    link = ''
    if request.method == 'POST':
        examData = request.json
        if(examData['input']!=''):
            utils.Globalflag= False
            utils.camera_manager.release()

            trustScore= utils.get_TrustScore(utils.get_resultId())
            totalMark=  math.floor(float(examData['input'])* 6.6667)
            if trustScore >=30:
                status="Fail(Cheating)"
                link = 'showResultFail'
            else:
                if totalMark < 50:
                    status="Fail"
                    link = 'showResultFail'
                else:
                    status="Pass"
                    link = 'showResultPass'
            utils.write_json({
                "Id": utils.get_resultId(),
                "Name": studentInfo['Name'],
                "TotalMark": totalMark,
                "TrustScore": max(100-trustScore, 0),
                "Status": status,
                "Date": time.strftime("%Y-%m-%d", time.localtime(time.time())),
                "StId": studentInfo['Id'],
                "Link" : profileName
            },"result.json")
            resultStatus= studentInfo['Name']+';'+str(totalMark)+';'+status+';'+time.strftime("%Y-%m-%d", time.localtime(time.time()))
        else:
            utils.Globalflag = True
            resultStatus=''
    return jsonify({"output": resultStatus, "link": link})

@app.route('/examResult')
def examResult():
    """Auto-termination endpoint — called by proctor.js when integrity threshold is breached."""
    global studentInfo
    utils.Globalflag = False
    utils.camera_manager.release()
    
    # Save result as cheating-fail
    trustScore = utils.get_TrustScore(utils.get_resultId())
    result_status = f"{studentInfo['Name']};0;Fail(Cheating);{time.strftime('%Y-%m-%d', time.localtime(time.time()))}"
    utils.write_json({
        "Id": utils.get_resultId(),
        "Name": studentInfo['Name'],
        "TotalMark": 0,
        "TrustScore": max(100 - trustScore, 0),
        "Status": "Fail(Cheating)",
        "Date": time.strftime("%Y-%m-%d", time.localtime(time.time())),
        "StId": studentInfo['Id'],
        "Link": profileName
    }, "result.json")
    
    return render_template('ExamResultFail.html', result_status=result_status)

@app.route('/showResultPass/<result_status>')
def showResultPass(result_status):
    return render_template('ExamResultPass.html',result_status=result_status)

@app.route('/showResultFail/<result_status>')
def showResultFail(result_status):
    return render_template('ExamResultFail.html',result_status=result_status)

#Admin Related
@app.route('/adminResults')
def adminResults():
    results = utils.getResults()
    return render_template('Results.html', results=results)

@app.route('/adminResultDetails/<resultId>')
def adminResultDetails(resultId):
    result_Details = utils.getResultDetails(resultId)
    return render_template('ResultDetails.html', resultDetials=result_Details)

@app.route('/adminResultDetailsVideo/<videoInfo>')
def adminResultDetailsVideo(videoInfo):
    return render_template('ResultDetailsVideo.html', videoInfo= videoInfo)

@app.route('/adminStudents')
def adminStudents():
    cursor, conn = get_db_cursor()
    cursor.execute("SELECT * FROM students where Role='STUDENT'")
    data = cursor.fetchall()
    cursor.close()
    if DB_TYPE == 'SQLITE': conn.close()
    return render_template('Students.html', students=data)

@app.route('/insertStudent', methods=['POST'])
def insertStudent():
    if request.method == "POST":
        name = request.form['username']
        email = request.form['email']
        password = request.form['password']
        cursor, conn = get_db_cursor()
        query = "INSERT INTO students (Name, Email, Password, Role) VALUES (%s, %s, %s, %s)" if DB_TYPE == 'MYSQL' else "INSERT INTO students (Name, Email, Password, Role) VALUES (?, ?, ?, ?)"
        cursor.execute(query, (name, email, password, 'STUDENT'))
        conn.commit()
        if DB_TYPE == 'SQLITE': conn.close()
        return redirect(url_for('adminStudents'))

@app.route('/deleteStudent/<string:stdId>', methods=['GET'])
def deleteStudent(stdId):
    flash("Record Has Been Deleted Successfully")
    cursor, conn = get_db_cursor()
    query = "DELETE FROM students WHERE ID=%s" if DB_TYPE == 'MYSQL' else "DELETE FROM students WHERE ID=?"
    cursor.execute(query, (stdId,))
    conn.commit()
    if DB_TYPE == 'SQLITE': conn.close()
    return redirect(url_for('adminStudents'))

@app.route('/updateStudent', methods=['POST', 'GET'])
def updateStudent():
    if request.method == 'POST':
        id_data = request.form['id']
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        cursor, conn = get_db_cursor()
        query = """
               UPDATE students
               SET Name=%s, Email=%s, Password=%s
               WHERE ID=%s
            """ if DB_TYPE == 'MYSQL' else """
               UPDATE students
               SET Name=?, Email=?, Password=?
               WHERE ID=?
            """
        cursor.execute(query, (name, email, password, id_data))
        conn.commit()
        if DB_TYPE == 'SQLITE': conn.close()
        return redirect(url_for('adminStudents'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=False)
