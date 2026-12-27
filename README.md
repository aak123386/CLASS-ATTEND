# Smart Classroom Attendance — RetinaFace Dashboard

A small Flask web dashboard for the first computer-vision stage of the classroom attendance project.

### What it does
- Upload a classroom photo or use the browser webcam.
- Run RetinaFace face detection on the image/frame.
- Draw bounding boxes and facial landmarks over the image preview.
- Crop each detected face and show the crops in a panel on the right.
- Display a confidence score and bounding-box coordinates.

This is **detection only**. It does not identify students by name or mark attendance. AdaFace matching, timetable lookup, section validation, and attendance database storage are later modules.

## Requirements
- Windows 10/11, 64-bit
- Python 3.10 or 3.11, 64-bit recommended
- Chrome or Edge for webcam use
- Internet access for installing packages and initial model setup

This project installs the TensorFlow backend for the `retina-face` library.

## Run on Windows
1. Extract the ZIP file.
2. Open PowerShell or Command Prompt in the `retinaface_dashboard` folder.
3. Create a virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   ```

   If Python 3.11 is not installed, install 64-bit Python 3.11 first.

4. Activate the environment in PowerShell:

   ```powershell
   .\\.venv\\Scripts\\Activate.ps1
   ```

   Or in Command Prompt:

   ```bat
   .venv\\Scripts\\activate.bat
   ```

5. Install the packages:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Start the server:

   ```powershell
   python app.py
   ```

7. Open **http://127.0.0.1:5000** in Chrome or Edge. Keep the terminal open while using the app.

The first detection can take longer while the model initialises and obtains any required pretrained weights.

## Use the dashboard
- **Choose image:** upload a classroom image; RetinaFace runs once and the detected face crops appear on the right.
- **Start webcam:** allow browser access; selected frames are sent to the local server about once every 1.4 seconds.
- **Detection threshold:** lower it a little if faces are being missed. A lower threshold can increase false detections.
- **Stop camera:** ends the webcam stream.

## Troubleshooting
- **`No module named retinaface`:** activate `.venv` and run `pip install -r requirements.txt`.
- **TensorFlow install error:** check you are using 64-bit Python 3.10 or 3.11 and recreate the virtual environment.
- **Camera denied:** allow camera permission for localhost and close apps already using the camera.
- **No faces detected:** try clearer images, better lighting, or a slightly lower threshold.
- **Slow detection:** use smaller images and close other CPU-heavy programs.
- **Port conflict:** in PowerShell run `$env:PORT=5001; python app.py`, then open `http://127.0.0.1:5001`.

## Privacy
Images and crops are processed by the local app and are not saved by this prototype. Do not use real student images without institutional approval and any required consent. Before a larger deployment, add appropriate access controls, secure storage, and retention/deletion rules.