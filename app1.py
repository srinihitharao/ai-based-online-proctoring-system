import cv2
from flask import Flask, render_template_string, request, redirect, url_for, Response

app = Flask(__name__)

# ---------- Login Credentials ----------
USERNAME = "nihitha"
PASSWORD = "1234"

# ---------- Face Detection Setup ----------
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
camera = cv2.VideoCapture(0)

def gen_frames():
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)

            # Draw rectangles around faces
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

            # Check conditions
            warning_text = None
            if len(faces) == 0:
                warning_text = "⚠️ No face detected!"
            elif len(faces) > 1:
                warning_text = "⚠️ Multiple faces detected!"

            # Show warning text on frame
            if warning_text:
                cv2.putText(frame, warning_text, (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)

            # Encode frame to JPEG for streaming
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

# ---------- HTML Pages ----------
login_page = """
<!DOCTYPE html>
<html>
<head>
    <title>Login - AI Proctoring</title>
</head>
<body>
    <h2>🔐 Login to AI Proctoring System</h2>
    <form method="POST" action="/login">
        <label>Username:</label>
        <input type="text" name="username" required><br><br>
        <label>Password:</label>
        <input type="password" name="password" required><br><br>
        <button type="submit">Login</button>
    </form>
</body>
</html>
"""

exam_page = """
<!DOCTYPE html>
<html>
<head>
    <title>Proctoring Page</title>
</head>
<body>
    <h2>📷 Live Proctoring</h2>
    <img src="{{ url_for('video_feed') }}" width="640" height="480">
    <br><br>
    <a href="/logout"><button>Logout</button></a>
</body>
</html>
"""
login_page = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Login - AI Proctoring</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * {
            box-sizing: border-box;
            font-family: Arial, sans-serif;
        }

        body {
            margin: 0;
            padding: 0;
            background: #f0f2f5;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
        }

        .login-container {
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 0 15px rgba(0,0,0,0.1);
            width: 100%;
            max-width: 400px;
        }

        h2 {
            text-align: center;
            margin-bottom: 20px;
            color: #333;
        }

        form {
            display: flex;
            flex-direction: column;
        }

        label {
            margin: 10px 0 5px;
            font-weight: bold;
        }

        input {
            padding: 10px;
            border: 1px solid #ccc;
            border-radius: 5px;
            font-size: 1em;
        }

        button {
            margin-top: 20px;
            padding: 12px;
            background-color: #007bff;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 1em;
            cursor: pointer;
        }

        button:hover {
            background-color: #0056b3;
        }

        @media (max-width: 500px) {
            .login-container {
                margin: 10px;
                padding: 20px;
            }

            h2 {
                font-size: 1.4em;
            }

            button {
                font-size: 0.9em;
            }
        }
    </style>
</head>
<body>
    <div class="login-container">
        <h2>🔐 Login to AI Proctoring System</h2>
        <form method="POST" action="/login">
            <label>Username:</label>
            <input type="text" name="username" required>

            <label>Password:</label>
            <input type="password" name="password" required>

            <button type="submit">Login</button>
        </form>
    </div>
</body>
</html>
"""


# ---------- Routes ----------
@app.route("/")
def home():
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == USERNAME and password == PASSWORD:
            return redirect(url_for("exam"))
        else:
            return "❌ Invalid credentials. Try again."
    return render_template_string(login_page)

@app.route("/exam")
def exam():
    return render_template_string(exam_page)

@app.route("/video_feed")
def video_feed():
    return Response(gen_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/logout")
def logout():
    return redirect(url_for("login"))

# ---------- Run ----------
if __name__ == "__main__":
    app.run(debug=True)
