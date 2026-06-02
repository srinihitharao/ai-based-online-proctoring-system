import streamlit as st
import PyPDF2
import docx
import hashlib

# ----------------- Simple Login System -----------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

users = {
    "admin": hash_password("admin123")  # username: admin / password: admin123
}

def login():
    st.title("🔐 Login - Legal Document Analyzer")

    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        if username in users and users[username] == hash_password(password):
            st.session_state.logged_in = True
            st.success("Login Successful! ✔")
        else:
            st.error("Invalid username or password ❌")

# ----------------- Read Document -----------------
def extract_text_from_pdf(file):
    pdf_reader = PyPDF2.PdfReader(file)
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text() + "\n"
    return text

def extract_text_from_docx(file):
    doc = docx.Document(file)
    return "\n".join([para.text for para in doc.paragraphs])

# ----------------- AI Legal Analyzer Logic -----------------
def analyze_legal_text(text):
    keywords = ["liability", "warranty", "lawsuit", "penalty",
                "confidential", "termination", "obligation", "breach"]

    found_keywords = [word for word in keywords if word.lower() in text.lower()]
    risk_score = len(found_keywords) * 10  # basic scoring

    result = f"📌 **Detected Legal Keywords:** {', '.join(found_keywords) if found_keywords else 'None'}\n\n"
    result += f"⚠️ **Risk Score:** {risk_score}/100\n\n"

    if risk_score > 50:
        result += "🚨 **High Risk Legal Document! Review carefully.**"
    elif risk_score > 20:
        result += "⚠️ **Medium Risk** - Needs review."
    else:
        result += "✅ **Low Risk** - Looks safe."

    return result

# ----------------- Dashboard Page -----------------
def dashboard():
    st.title("⚖️ AI Powered Legal Document Analyzer")
    st.write("Upload a legal document to analyze risks and clauses.")

    uploaded_file = st.file_uploader("Upload PDF/DOCX", type=["pdf", "docx"])

    if uploaded_file is not None:
        if uploaded_file.name.endswith(".pdf"):
            text = extract_text_from_pdf(uploaded_file)
        else:
            text = extract_text_from_docx(uploaded_file)

        st.subheader("📄 Extracted Text:")
        st.text(text[:1000] + "...")  # Preview

        st.subheader("🤖 AI Analysis Result:")
        st.write(analyze_legal_text(text))

    if st.button("Logout"):
        st.session_state.logged_in = False

# ----------------- App Controller -----------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    login()
else:
    dashboard()
