# Class Attend – Smart Classroom Attendance System

A computer-vision-based classroom monitoring project designed to automate the initial stages of student attendance using classroom images and video.

The current prototype focuses on face detection using RetinaFace through a Flask-based web dashboard.

## Project Overview

Class Attend aims to simplify classroom attendance by reducing the need for manual attendance marking. The system uses computer vision to detect faces from classroom images and webcam frames.

The current implementation demonstrates the face detection stage. Student identification and automated attendance management are planned as subsequent modules.

## Features

- Upload classroom images for face detection.
- Use a browser webcam for real-time frame processing.
- Detect multiple faces using RetinaFace.
- Display bounding boxes and facial landmarks.
- Show individual detected face crops.
- Display detection confidence scores and bounding-box coordinates.
- Simple Flask-based web dashboard.

## Technologies Used

- Python
- Flask
- RetinaFace
- TensorFlow
- HTML
- CSS
- JavaScript
- OpenCV

## Project Screenshots

### HOME PAGE
![Home Page](project_images/homepage.png)

### Face Detection
![Face Detection](project_images/facedetection.png)

### Attendance Interface
![Attendance Interface](project_images/attendance_result.png)

## Project Structure


Class-Attend/
│
├── app.py
├── register_students.py
├── rebuild_embeddings.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── templates/
│   └── index.html
│
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
└── project_images/
    ├── homepage.png
    ├── face-detection.png
    ├── detected-faces.png
    └── attendance-result.png

## Installation and Setup

**Requirements**
- Windows 10/11
- Python 3.10 or 3.11 (64-bit recommended)
- Chrome or Edge

**Steps**

1. Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

2. Open the project directory:

```bash
cd Class-Attend
```

3. Create a virtual environment:

```bash
py -3.11 -m venv .venv
```

4. Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

5. Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

6. Run the Flask application:

```bash
python app.py
```

7. Open in your browser:

http://127.0.0.1:5000

## Current Development Status

**Implemented**
- Flask dashboard
- Image upload
- Webcam frame processing
- RetinaFace face detection
- Face crop display

**Future Development**
- AdaFace-based student identification
- Student database integration
- Faculty and timetable validation
- Section-wise student verification
- Automated attendance storage

## Privacy

The current prototype processes images locally. Do not use real student images without institutional approval and required consent. Future deployment will require appropriate access controls and data-retention policies.

## Project Goal

To develop a practical classroom attendance solution that combines computer vision with student verification and attendance management.
