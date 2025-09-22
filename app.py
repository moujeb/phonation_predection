import os
import tempfile
from flask import Flask, render_template, request, jsonify
import os
import speech_recognition as sr
from tensorflow.keras.models import load_model
import numpy as np
import soundfile as sf
from clean import downsample_mono, envelope
from kapre.time_frequency import STFT, Magnitude, ApplyFilterbank, MagnitudeToDecibel

# Phonation classes and colors
CLASS_NAMES = ['breathy', 'flow', 'fry', 'neutral', 'pressed', 'straight']
PHONATION_COLORS = {
    'breathy': 'blue',
    'flow': 'green',
    'fry': 'orange',
    'neutral': 'gray',
    'pressed': 'red',
    'straight': 'purple'
}

# Load your model
MODEL_PATH = "models/conv1d.h5"  # change to conv1d.h5 or conv2d.h5 if needed
model = load_model(MODEL_PATH,
    custom_objects={'STFT': STFT, 'Magnitude': Magnitude, 'ApplyFilterbank': ApplyFilterbank, 'MagnitudeToDecibel': MagnitudeToDecibel}
)

# Flask app
app = Flask(__name__)

def predict_phonation(wav_path):
    rate, wav = downsample_mono(wav_path)
    mask, env = envelope(wav, rate, threshold=0.02)
    clean_wav = wav[mask]

    step = int(rate * 1.0)  # 1-second slices
    batch = []
    for i in range(0, len(clean_wav), step):
        sample = clean_wav[i:i+step].reshape(-1,1)
        if sample.shape[0] < step:
            tmp = np.zeros((step,1), dtype=np.float32)
            tmp[:sample.shape[0], :] = sample
            sample = tmp
        batch.append(sample)
    X_batch = np.array(batch, dtype=np.float32)

    y_pred = model.predict(X_batch)
    y_mean = np.mean(y_pred, axis=0)

    pred_class_index = np.argmax(y_mean)
    pred_class_name = CLASS_NAMES[pred_class_index]

    percentages = [{'type': CLASS_NAMES[i], 'percent': float(y_mean[i]*100)} for i in range(len(CLASS_NAMES))]
    return pred_class_name, percentages

def color_vowels(text, phonation_type):
    vowels = "AEIOUaeiou"
    color = PHONATION_COLORS.get(phonation_type, "black")
    colored = ""
    for char in text:
        if char in vowels:
            colored += f"<span style='color:{color}'>{char}</span>"
        else:
            colored += char
    return colored

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/analyze", methods=["POST"])
def analyze():
    if "audio" not in request.files:
        return jsonify({"error": "No audio uploaded"}), 400

    audio_file = request.files["audio"]
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
        audio_file.save(tmp_path)

    # Ensure proper PCM WAV
    data, samplerate = sf.read(tmp_path)
    tmp_wav_path = tmp_path.replace(".wav","_pcm.wav")
    sf.write(tmp_wav_path, data, samplerate, subtype="PCM_16")

    # Speech recognition
    r = sr.Recognizer()
    with sr.AudioFile(tmp_wav_path) as source:
        audio = r.record(source)
    try:
        transcription = r.recognize_google(audio)
    except sr.UnknownValueError:
        transcription = "(Could not understand audio)"
    except sr.RequestError:
        transcription = "(Speech recognition service error)"

    # Phonation prediction
    phonation_type, percentages = predict_phonation(tmp_wav_path)
    colored_text = color_vowels(transcription, phonation_type)

    # Cleanup temp files
    os.remove(tmp_path)
    os.remove(tmp_wav_path)

    return jsonify({
        "transcription": transcription,
        "phonation_type": phonation_type,
        "phonation_percentages": percentages,
        "colored_text": colored_text
    })

@app.route('/upload')
def upload_page():
    return render_template('upload.html')

@app.route('/analyze_batch', methods=['POST'])
def analyze_batch():
    if 'files' not in request.files:
        return jsonify({'error': 'No file part in the request'}), 400

    files = request.files.getlist('files')
    if not files:
        return jsonify({'error': 'No selected files'}), 400

    results = []
    for file in files:
        if file.filename == '':
            continue
        
        # Save file temporarily to process it
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
            file.save(tmp_path)

        # Process the file for analysis
        data, samplerate = sf.read(tmp_path)
        tmp_wav_path = tmp_path.replace(".wav","_pcm.wav")
        sf.write(tmp_wav_path, data, samplerate, subtype="PCM_16")
        
        # Perform speech recognition
        r = sr.Recognizer()
        with sr.AudioFile(tmp_wav_path) as source:
            audio = r.record(source)
        try:
            transcription = r.recognize_google(audio)
        except sr.UnknownValueError:
            transcription = "(Could not understand audio)"
        except sr.RequestError:
            transcription = "(Speech recognition service error)"
        
        # Perform phonation prediction
        _, percentages = predict_phonation(tmp_wav_path)
        
        # Store results for this file
        analysis_result = {
            "name": os.path.splitext(file.filename)[0],
            "transcription": transcription,
            "phonation_percentages": percentages
        }
        results.append(analysis_result)
        
        # Clean up temp files
        os.remove(tmp_path)
        os.remove(tmp_wav_path)

    return jsonify({'results': results})

if __name__ == "__main__":
    app.run(debug=True)