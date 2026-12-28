# CLASS ATTEND
### Smart Classroom Attendance System Using RetinaFace & AdaFace

Class Attend is a computer-vision-based project designed to explore automated student attendance in classrooms. It aims to reduce the time spent on traditional attendance methods by using classroom images and camera input to detect student faces.

The project uses **RetinaFace for face detection** and includes **AdaFace as the face-recognition module** for the next stage of development.

The current Flask dashboard demonstrates classroom image processing, face detection, bounding boxes, facial landmarks and individual face extraction.


## 1. Problem Statement

Traditional attendance methods can consume valuable classroom time. In large classrooms, biometric attendance systems may also create queues and delays.

Class Attend explores a camera-based approach in which classroom images can be processed to detect multiple faces and support the development of an automated attendance workflow.

## 2. Proposed Solution

The proposed system is being developed through the following stages:

1. Capture a classroom image or webcam frame.
2. Detect multiple faces using RetinaFace.
3. Extract individual face regions from the detected image.
4. Generate facial embeddings using AdaFace.
5. Compare embeddings with registered student data.
6. Develop attendance validation using classroom, faculty and timetable information.

**Current implementation:** RetinaFace-based face detection through a Flask dashboard. AdaFace source code is included separately, and its integration into the dashboard is pending.

## 3. Technologies and Algorithms
```
| Technology / Algorithm | Purpose |
| Python | Core programming language |
| Flask | Backend web application |
| RetinaFace | Face detection and facial landmark localisation |
| AdaFace | Face embedding and recognition module |
| HTML | Dashboard structure |
| CSS | User interface styling |
| JavaScript | Frontend interactions |
| CSV | Student and attendance-related records |
```
### RetinaFace — Face Detection

RetinaFace is the primary face-detection algorithm used in the current implementation.

It is responsible for:
- Detecting multiple faces in classroom images.
- Locating faces using bounding boxes.
- Detecting facial landmarks.
- Providing confidence scores for detected faces.
- Supporting individual face-crop extraction.

### AdaFace — Face Recognition

AdaFace is included as a separate face-recognition module.

Its role in the proposed pipeline is to:
- Generate facial feature embeddings.
- Support comparison between detected faces and registered student data.
- Help develop student identity matching.

AdaFace integration with the current Flask dashboard is still pending.

## 4. System Architecture
   ```
       Classroom Camera / Image
                 |
                 v
           Flask Dashboard
                 |
                 v
       RETINAFACE DETECTION
                 |
                 v
        Face Bounding Boxes
        and Facial Landmarks
                 |
                 v
        Individual Face Crops
                 |
                 v
        ADAFACE EMBEDDINGS
          (Integration Pending)
                 |
                 v
       Registered Student Data
                 |
                 v
       Student Identity Matching
                 |
                 v
        Attendance Validation
    ```
The first three stages are implemented in the current dashboard. The subsequent recognition and attendance stages represent ongoing and planned development.

## 5. Key Features

- Classroom image upload.
- Browser webcam capture.
- Multiple-face detection using RetinaFace.
- Bounding-box visualisation.
- Facial landmark detection.
- Individual face-crop extraction.
- Detection confidence and bounding-box coordinates.
- Flask-based interactive dashboard.
- Separate student registration and embedding-related utilities.
- AdaFace source module included in the repository.

## 6. Project Structure
```txt
CLASS-ATTEND/
│
├── AdaFace/
│   └── Face recognition module source
│
├── data/
│   ├── students.csv
│   ├── attendance_records.csv
│   ├── students/
│   └── uploads/
│
├── input_videos/
│
├── project_images/
│   ├── homepage.png
│   ├── facedetection.png
│   └── attendance_result.png
│
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
├── student_images/
│
├── templates/
│   └── dashboard.html
│
├── app.py
├── register_students.py
├── rebuild_embeddings.py
├── requirements.txt
├── .gitignore
└── README.md
  ```
## 7. Dashboard Screenshots

### Homepage

![Class Attend Dashboard](project_images/homepage.png)

### Face Detection

![RetinaFace Detection](project_images/facedetection.png)

### Attendance Result Preview

![Attendance Result](project_images/attendance_result.png)

## 8. Installation and Setup

### Prerequisites

- Windows 10/11
- Python 3.11 (64-bit recommended)
- Git
- Chrome or Microsoft Edge

### Step 1: Clone the Repository

```bash
git clone https://github.com/aak123386/CLASS-ATTEND.git
```

### Step 2: Navigate to the Project

```bash
cd CLASS-ATTEND
```

### Step 3: Create a Virtual Environment

```bash
py -3.11 -m venv .venv
```

### Step 4: Activate the Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 5: Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 6: Run the Application

```bash
python app.py
```

### Step 7: Open the Dashboard

Open the following address in your browser:

```text
http://127.0.0.1:5000
```

## 9. Development Status
```
| Component | Status |
| Flask dashboard | Implemented |
| Image upload | Implemented |
| Webcam capture | Implemented |
| RetinaFace face detection | Implemented |
| Facial landmark detection | Implemented |
| Face crop extraction | Implemented |
| Student registration utilities | Available |
| AdaFace source code | Included separately |
| AdaFace dashboard integration | Implemented |
| Student identity matching | Implemented |
| Attendance validation | Implemented |
| Faculty and timetable validation | Planned |
| ERP integration | Future scope |
```
## 10. Future Enhancements

- Integrate AdaFace with the RetinaFace detection pipeline.
- Match detected faces with registered student records.
- Improve recognition in crowded classroom environments.
- Add section-wise and classroom-wise validation.
- Introduce faculty and lecture timetable verification.
- Maintain validated attendance records.
- Explore integration with the existing college ERP system.

## 11. Privacy and Responsible Use

This project is a prototype. Real student photographs and attendance records should only be used with appropriate institutional approval and consent. A larger deployment should include access controls, secure storage and data-retention policies.

## 12. Repository

**GitHub:** https://github.com/aak123386/CLASS-ATTEND

---

*Class Attend — Making classroom attendance smarter through computer vision.*
