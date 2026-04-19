MANUAL MIND - README

1. Open terminal in the project folder

2. Create virtual environment
python3 -m venv .venv

3. Activate virtual environment

MacOS:
source .venv/bin/activate

Windows:
.venv\Scripts\activate

4. Install requirements
pip install -r requirements.txt

5. Run the Streamlit app
streamlit run app.py

6. Open the app in browser
http://localhost:8501

7. Connect the OBD device
- Plug in the OBD adapter
- Start the vehicle / ignition
- Go to "Connect OBD" in the app
- Press "Connect OBD"

8. Start a new drive
- Go to "New Drive"
- Press "BEGIN DRIVE"

9. End the drive
- Press "END DRIVE"

10. View results
- Go to "Drive Summary"
- Or use "History/Demo Mode" to analyse a saved CSV log

MAIN FILES USED
- app.py
- collector.py
- gear_tracker.py
- analysis.py
- scorer.py
- feedback.py

NOTES
- Live drive logs are saved in the drive_logs folder
- requirements are listed in requirements.txt
