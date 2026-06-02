import cv2
from flask import Flask, render_template_string, request, redirect, url_for, Response

app = Flask(__name__)

# ---------- Login Credentials ----------
USERNAME = "nihitha"
PASSWORD = "1234"

# ---------- Face Detection Setup ----------
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

camera = cv2.VideoCapture(0)  # open default webcam


# ---------- HTML Templates ----------
login_page = """
<!doctype html>
<title>Login</title>
<h2>Login Page</h2>
<form method="POST">
  <input type="text" name="username" placeholder="Username" required><br><br>
  <input type="password" name="password" placeholder="Password" required><br><br>
  <button type="submit">Login</button>
</form>
"""

home_page = """
<!doctype html>
<title>Home</title>
<h2>Welcome, you are logged in!</h2>
<img src="{{ url_for('video_feed') }}" width="640" height="480">
"""

# ---------- Routes ----------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        if username == USERNAME and password == PASSWORD:
            return redirect(url_for("home"))
        else:
            return "<h3>Invalid credentials, try again.</h3>" + login_page
    return login_page


@app.route("/home")
def home():
    return render_template_string(home_page)


def generate_frames():
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            # Convert to grayscale
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)

            # Draw rectangles around faces
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)

            # Encode frame to JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')


@app.route("/video_feed")
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == "__main__":
    app.run(debug=True)
