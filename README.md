# CLASS ATTEND
### Smart Classroom Attendance System Using RetinaFace & AdaFace

Class Attend is a computer-vision-based classroom attendance project designed to make the attendance process smarter and more efficient.

The system uses **RetinaFace for face detection** and **AdaFace for face recognition and facial feature extraction**. A Flask-based web dashboard provides an interface to process classroom images and webcam input.

The project aims to reduce the time and manual effort involved in traditional attendance methods by exploring camera-based student detection and recognition.

---

## 1. Problem Statement

Traditional classroom attendance methods can consume valuable lecture time, particularly in classrooms with a large number of students.

Biometric attendance systems may also require students to wait in queues, making the process inconvenient.

Class Attend explores a camera-based approach that can process classroom images, detect multiple faces and support automated student recognition and attendance management.

## 2. Proposed Solution

Class Attend combines two computer-vision models:

- **RetinaFace:** Detects faces in classroom images and identifies their locations.
- **AdaFace:** Processes detected faces and generates facial embeddings for recognition.

The Flask dashboard connects the different stages and provides a user-friendly interface for interacting with the system.

The project also includes student registration and embedding-related utilities to support the recognition workflow.

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Flask | Backend web application |
| RetinaFace | Face detection and facial landmark localisation |
| AdaFace | Face recognition and facial embedding generation |
| HTML | Dashboard structure |
| CSS | Dashboard styling |
| JavaScript | Frontend interactions |
| CSV | Student and attendance-related records |

## 4. Core Algorithms

### RetinaFace — Face Detection

RetinaFace is used as the primary face-detection algorithm.

Its role includes:

- Detecting multiple faces in classroom images.
- Locating faces using bounding boxes.
- Detecting facial landmarks.
- Providing confidence scores for detected faces.
- Supporting individual face-crop extraction.

### AdaFace — Face Recognition

AdaFace is integrated into the project as the face-recognition component.

Its role includes:

- Processing detected face images.
- Generating 512-dimensional facial embeddings.
- Extracting discriminative facial features.
- Supporting facial similarity comparison and student recognition.

Together, RetinaFace and AdaFace form the computer-vision pipeline of Class Attend.

## 5. System Workflow

```text
       Classroom Image / Webcam
                  |
                  v
            Flask Dashboard
                  |
                  v
        RetinaFace Face Detection
                  |
                  v
          Facial Landmarks
          and Bounding Boxes
                  |
                  v
           Face Extraction
                  |
                  v
           AdaFace Model
                  |
                  v
        Facial Embedding Generation
                  |
                  v
        Student Recognition Workflow
                  |
                  v
         Attendance Management
```

## 6. Key Features

- Upload classroom images through the web dashboard.
- Capture images using the browser webcam.
- Detect multiple faces using RetinaFace.
- Display bounding boxes and facial landmarks.
- Extract individual face crops.
- Display detection confidence and bounding-box coordinates.
- Process faces using the integrated AdaFace module.
- Generate facial embeddings.
- Student registration and embedding-related utilities.
- Flask-based interactive dashboard.

## 7. Project Structure

```text
CLASS-ATTEND/
│
├── AdaFace/
│   ├── face_alignment/
│   ├── inference.py
│   ├── net.py
│   ├── README.md
│   └── LICENSE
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

## 8. Dashboard Screenshots

### Homepage

![Class Attend Homepage](project_images/homepage.png)

### Face Detection

![RetinaFace Face Detection](project_images/facedetection.png)

### Attendance Result

![Attendance Result](project_images/attendance_result.png)

## 9. Installation and Setup

### Prerequisites

- Windows 10 or Windows 11
- Python 3.11 (64-bit recommended)
- Git
- Google Chrome or Microsoft Edge
- Internet connection for installing dependencies

### Step 1: Clone the Repository

```bash
git clone https://github.com/aak123386/CLASS-ATTEND.git
```

### Step 2: Open the Project Directory

```bash
cd CLASS-ATTEND
```

### Step 3: Create a Virtual Environment

```bash
py -3.11 -m venv .venv
```

### Step 4: Activate the Virtual Environment

For PowerShell:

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

Open your browser and visit:

```text
http://127.0.0.1:5000
```

## 10. Development Status

| Component | Status |
|---|---|
| Flask web dashboard | Implemented |
| Classroom image upload | Implemented |
| Webcam capture | Implemented |
| RetinaFace face detection | Implemented |
| Facial landmark detection | Implemented |
| Face crop extraction | Implemented |
| AdaFace integration | Implemented |
| Facial embedding generation | Implemented |
| Student registration utilities | Available |
| Embedding generation utilities | Available |
| Attendance validation | Further development |
| Faculty and timetable verification | Planned |
| College ERP integration | Future scope |

## 11. Future Scope

The project can be extended with the following improvements:

- Improve student recognition in crowded classroom environments.
- Develop reliable section-wise student verification.
- Integrate faculty and lecture timetable validation.
- Improve attendance record management.
- Add safeguards against duplicate or incorrect attendance entries.
- Explore integration with the existing college ERP system.
- Improve processing performance for classroom video streams.

## 12. Privacy and Responsible Use

Class Attend is a prototype involving facial data. Real student photographs and attendance records should only be used with appropriate institutional approval and consent.

A larger deployment should include secure storage, access controls and suitable data-retention and deletion policies.

## 13. Repository

**GitHub Repository:** [CLASS-ATTEND](https://github.com/aak123386/CLASS-ATTEND)

---

*Class Attend — Making classroom attendance smarter through computer vision.*
