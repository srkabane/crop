from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify
import pickle
import sqlite3
from googletrans import Translator

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Load ML model once at startup
with open('crop_model.pkl', 'rb') as f:
    model = pickle.load(f)

# --- Database Setup ---
def init_db():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            email_or_phone TEXT PRIMARY KEY,
            password TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- Routes ---

@app.route('/')
def home():
    user = session.get('user', 'Guest')
    return render_template('home.html', user=user)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['identifier']   # Email or Phone
        pwd = request.form['password']
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM users WHERE email_or_phone = ?", (identifier,))
        row = cursor.fetchone()
        conn.close()
        if row and row[0] == pwd:
            session['user'] = identifier
            return redirect('/crop-form')
        else:
            return render_template('login.html', message='Invalid credentials')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        identifier = request.form['identifier']  # Email or Phone
        pwd = request.form['password']
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email_or_phone = ?", (identifier,))
        if cursor.fetchone():
            conn.close()
            return render_template('signup.html', message='User already exists')
        cursor.execute("INSERT INTO users (email_or_phone, password) VALUES (?, ?)", (identifier, pwd))
        conn.commit()
        conn.close()
        return redirect('/login')
    return render_template('signup.html')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        identifier = request.form['identifier']  # Email or Phone
        new_pwd = request.form['new_password']
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email_or_phone = ?", (identifier,))
        if cursor.fetchone():
            cursor.execute("UPDATE users SET password = ? WHERE email_or_phone = ?", (new_pwd, identifier))
            conn.commit()
            conn.close()
            return redirect('/login')
        else:
            conn.close()
            return render_template('forgot_password.html', message='User does not exist')
    return render_template('forgot_password.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('You have been logged out.')
    return redirect('/login')

@app.route('/crop-form', methods=['GET', 'POST'])
def crop_form():
    if 'user' not in session:
        return redirect('/login')

    username = session['user']

    if request.method == 'POST':
        try:
            # Validate inputs and convert to floats
            features = []
            for key in ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall']:
                value = request.form.get(key)
                if not value or value.strip() == '':
                    raise ValueError(f"Missing input for {key}")
                features.append(float(value))

            prediction = model.predict([features])[0]
            image_path = url_for('static', filename=f"images/{prediction.lower()}.jpg")  # ← MODIFIED HERE
            return render_template('crop_form.html', crop=prediction, image=image_path, username=username)
        except ValueError as ve:
            return render_template('crop_form.html', message=str(ve), username=username)
        except Exception as e:
            print("Prediction Error:", e)
            return render_template('crop_form.html', message="Please enter valid numeric values.", username=username)

    return render_template('crop_form.html', username=username)

def analyze_soil_health(ph, n, p, k):
    # This is a mock function. In a real application, this would be a more complex model.
    analysis = ""
    # pH analysis
    if ph < 6.0:
        analysis += f"pH level ({ph}) is too acidic. Consider adding lime to raise the pH.\\n"
    elif ph > 7.5:
        analysis += f"pH level ({ph}) is too alkaline. Consider adding sulfur or organic matter to lower the pH.\\n"
    else:
        analysis += f"pH level ({ph}) is optimal.\\n"

    # Nitrogen analysis
    if n < 10:
        analysis += f"Nitrogen level ({n} ppm) is low. Consider adding nitrogen-rich fertilizers or compost.\\n"
    elif n > 20:
        analysis += f"Nitrogen level ({n} ppm) is high. This can harm some plants and the environment.\\n"
    else:
        analysis += f"Nitrogen level ({n} ppm) is optimal.\\n"

    # Phosphorus analysis
    if p < 10:
        analysis += f"Phosphorus level ({p} ppm) is low. Consider adding phosphate fertilizers or bone meal.\\n"
    elif p > 20:
        analysis += f"Phosphorus level ({p} ppm) is high. This can lead to nutrient imbalances.\\n"
    else:
        analysis += f"Phosphorus level ({p} ppm) is optimal.\\n"

    # Potassium analysis
    if k < 100:
        analysis += f"Potassium level ({k} ppm) is low. Consider adding potash or wood ash.\\n"
    elif k > 200:
        analysis += f"Potassium level ({k} ppm) is high. This can interfere with the uptake of other nutrients.\\n"
    else:
        analysis += f"Potassium level ({k} ppm) is optimal.\\n"

    return analysis

def predict_pest_disease(crop, region):
    # This is a mock function. In a real application, this would involve a more complex model.
    # The 'region' parameter is not used in this simple version, but could be in a more advanced one.

    pest_data = {
        'rice': [{
            'name': 'Rice Blast',
            'description': 'A fungal disease that can affect all parts of the rice plant.',
            'image_url': 'https://upload.wikimedia.org/wikipedia/commons/thumb/8/87/Rice_blast_Magnaporthe_grisea.jpg/1280px-Rice_blast_Magnaporthe_grisea.jpg'
        }],
        'maize': [{
            'name': 'Maize Rust',
            'description': 'A fungal disease that causes reddish-brown pustules on the leaves.',
            'image_url': 'https://upload.wikimedia.org/wikipedia/commons/5/5a/Puccinia_sorghi_Schwein._1538032.jpg'
        }],
        'cotton': [{
            'name': 'Cotton Bollworm',
            'description': 'A major pest that attacks the cotton bolls, causing significant damage.',
            'image_url': 'https://upload.wikimedia.org/wikipedia/commons/b/b6/Cotton_bullworm.jpg'
        }]
    }

    return pest_data.get(crop.lower(), [])

@app.route('/pest-disease', methods=['GET', 'POST'])
def pest_disease():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        try:
            crop = request.form['crop']
            region = request.form['region']

            pests = predict_pest_disease(crop, region)

            if not pests:
                message = "No pest or disease information found for this crop."
                return render_template('pest_disease.html', message=message)

            return render_template('pest_disease.html', pests=pests)
        except KeyError:
            return render_template('pest_disease.html', message="Please provide both crop and region.")

    return render_template('pest_disease.html')

@app.route('/soil-health', methods=['GET', 'POST'])
def soil_health():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        try:
            ph = float(request.form['ph'])
            n = float(request.form['N'])
            p = float(request.form['P'])
            k = float(request.form['K'])

            analysis_result = analyze_soil_health(ph, n, p, k)

            return render_template('soil_health.html', analysis=analysis_result)
        except (ValueError, KeyError):
            return render_template('soil_health.html', message="Please enter valid numeric values for all fields.")

    return render_template('soil_health.html')

def predict_crop_by_weather(temperature, rainfall, soil_type):
    # This is a mock function. In a real application, this would be a more complex model.
    crops = []
    if rainfall > 200 and temperature > 20 and soil_type == 'Clay':
        crops.append('Rice')
    if 100 <= rainfall <= 200 and 20 <= temperature <= 25 and soil_type == 'Loamy':
        crops.append('Maize')
    if rainfall < 100 and temperature < 20 and soil_type == 'Loamy':
        crops.append('Wheat')
    if rainfall > 200 and temperature > 25 and soil_type == 'Clay':
        crops.append('Sugarcane')
    if 100 <= rainfall <= 200 and temperature > 25 and soil_type == 'Sandy':
        crops.append('Cotton')

    if not crops:
        crops.append("No specific crop recommendation for these conditions. Consider general-purpose crops for your region.")

    return crops

@app.route('/weather-prediction', methods=['GET', 'POST'])
def weather_prediction():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        try:
            temperature = float(request.form['temperature'])
            rainfall = float(request.form['rainfall'])
            soil_type = request.form['soil_type']

            suggested_crops = predict_crop_by_weather(temperature, rainfall, soil_type)

            return render_template('weather_prediction.html', crops=suggested_crops)
        except (ValueError, KeyError):
            return render_template('weather_prediction.html', message="Please enter valid numeric values for all fields.")

    return render_template('weather_prediction.html')

@app.route('/chatbot')
def chatbot():
    if 'user' not in session:
        return redirect('/login')
    return render_template('chatbot.html')

def get_bot_response(message):
    # Simple rule-based responses
    if "soil" in message:
        return "I can help with soil health. What would you like to know?"
    elif "weather" in message:
        return "I can provide weather-based crop predictions. What is the weather like?"
    elif "pest" in message or "disease" in message:
        return "I can help with pest and disease prediction. What crop are you concerned about?"
    elif "hello" in message or "hi" in message:
        return "Hello! How can I help you today?"
    else:
        return "I'm sorry, I don't understand. I can help with soil health, weather-based crop prediction, and pest/disease prediction."

@app.route('/ask-chatbot', methods=['POST'])
def ask_chatbot():
    if 'user' not in session:
        return jsonify({'response': 'Please login to use the chatbot.'})

    data = request.get_json()
    user_message = data['message']
    language = data.get('language', 'en')

    translator = Translator()

    try:
        # Translate user message to English for processing
        translated_to_en = translator.translate(user_message, src=language, dest='en')
        processed_message = translated_to_en.text.lower()

        # Get bot response in English
        bot_response_en = get_bot_response(processed_message)

        # Translate bot response back to the original language
        translated_response = translator.translate(bot_response_en, src='en', dest=language)

        return jsonify({'response': translated_response.text})
    except Exception as e:
        print(f"Chatbot Error: {e}")
        return jsonify({'response': 'Sorry, something went wrong with the translation.'})

if __name__ == '__main__':
    app.run(debug=True)
