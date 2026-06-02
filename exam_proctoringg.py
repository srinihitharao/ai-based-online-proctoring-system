import streamlit as st
import cv2
import numpy as np

# --- Initialize session state ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "face_verified" not in st.session_state:
    st.session_state.face_verified = False
if "exam_submitted" not in st.session_state:
    st.session_state.exam_submitted = False
if "answers" not in st.session_state:
    st.session_state.answers = {}

# --- Load Haar Cascade for face detection ---
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# --- Login Page ---
def login_page():
    st.title("Login Page")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    
    if st.button("Login"):
        if username == "nihitha" and password == "1234":
            st.session_state.logged_in = True
            st.success("Login Successful! Proceed to face verification.")
        else:
            st.error("Invalid credentials")

# --- Face Verification Page ---
def face_verification_page():
    st.title("Live Proctoring - Face Verification")
    st.write("Please stay in front of the camera. Only one face should be visible.")

    camera_input = st.camera_input("Camera")

    if camera_input is not None:
        file_bytes = np.asarray(bytearray(camera_input.read()), dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        if len(faces) == 0:
            st.warning("⚠ No face detected. Stay in front of the camera.")
            st.session_state.face_verified = False
        elif len(faces) > 1:
            st.warning("⚠ Multiple faces detected. Only one candidate allowed.")
            st.session_state.face_verified = False
        else:
            st.success("✅ Face verified. You can proceed to the exam.")
            st.session_state.face_verified = True

# --- Exam Page ---
def exam_page():
    st.title("Exam Page")
    st.write("Answer the questions below. Camera is being monitored continuously.")

    # Camera monitoring
    camera_input = st.camera_input("Camera (Live Proctoring)")

    if camera_input is not None:
        file_bytes = np.asarray(bytearray(camera_input.read()), dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        if len(faces) == 0:
            st.warning("⚠ No face detected! Stay in front of the camera.")
        elif len(faces) > 1:
            st.warning("⚠ Multiple faces detected! Only one candidate allowed.")
        else:
            st.info("✅ Face detected. Exam in progress.")

    # Exam questions with auto-save
    st.session_state.answers["q1"] = st.text_input("1. What is 2 + 2?", value=st.session_state.answers.get("q1", ""))
    st.session_state.answers["q2"] = st.text_input("2. What is the capital of France?", value=st.session_state.answers.get("q2", ""))

    if st.button("Submit Exam"):
        st.session_state.exam_submitted = True
        st.success("Exam submitted successfully!")
        st.write("Your answers:", st.session_state.answers)

# --- Main Logic ---
if not st.session_state.logged_in:
    login_page()
elif st.session_state.logged_in and not st.session_state.face_verified:
    face_verification_page()
elif st.session_state.logged_in and st.session_state.face_verified and not st.session_state.exam_submitted:
    exam_page()
elif st.session_state.exam_submitted:
    st.success("✅ Exam already submitted.")
    st.write("Your answers:", st.session_state.answers)
