let mediaRecorder;
let audioChunks = [];
let wavesurfer;

const recordBtn = document.getElementById("recordBtn");
const statusMessageEl = document.getElementById("statusMessage");
const transcriptionEl = document.getElementById("transcription");
const coloredTextEl = document.getElementById("coloredText");
const percentagesEl = document.getElementById("percentages");
const colorReferenceEl = document.getElementById("colorReference");
const waveformContainer = document.getElementById("waveform");

// Initialize WaveSurfer
wavesurfer = WaveSurfer.create({
    container: '#waveform',
    waveColor: '#a8a29e',
    progressColor: '#546e7a',
    cursorColor: '#546e7a',
    height: 120,
    barWidth: 2,
    barRadius: 2,
    responsive: true
});

let recording = false;

recordBtn.addEventListener("click", async () => {
    if (!recording) {
        statusMessageEl.textContent = "Recording...";
        transcriptionEl.textContent = "";
        coloredTextEl.innerHTML = "";
        percentagesEl.innerHTML = "";

        // Start recording
        audioChunks = [];
        try {
            let stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            mediaRecorder.start();
            recording = true;
            recordBtn.classList.add("recording");

            // Stop the stream tracks when recording stops
            mediaRecorder.onstop = () => {
                stream.getTracks().forEach(track => track.stop());
            };

            mediaRecorder.ondataavailable = e => {
                audioChunks.push(e.data);
            };

            mediaRecorder.onstop = async () => {
                const blob = new Blob(audioChunks, { type: 'audio/wav' });
                wavesurfer.loadBlob(blob);
                statusMessageEl.textContent = "Analyzing...";

                let formData = new FormData();
                formData.append("audio", blob, "recording.wav");

                try {
                    const response = await fetch("/analyze", {
                        method: "POST",
                        body: formData
                    });

                    if (!response.ok) {
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }

                    const data = await response.json();
                    transcriptionEl.textContent = data.transcription;
                    coloredTextEl.innerHTML = data.colored_text;

                    percentagesEl.innerHTML = "";
                    data.phonation_percentages.forEach(p => {
                        let li = document.createElement("li");
                        li.textContent = `${p.type}: ${p.percent.toFixed(1)}%`;
                        
                        // Use data attributes to get the color
                        const colorRefElement = colorReferenceEl.querySelector(`[data-type="${p.type}"]`);
                        if (colorRefElement) {
                           li.style.color = window.getComputedStyle(colorRefElement).color;
                        }
                        
                        percentagesEl.appendChild(li);
                    });
                    
                    statusMessageEl.textContent = "Analysis complete!";

                } catch (e) {
                    console.error("Error analyzing audio:", e);
                    statusMessageEl.textContent = "Error during analysis.";
                    alert("Error analyzing audio.");
                }
            };
        } catch (e) {
            console.error("Error accessing microphone:", e);
            statusMessageEl.textContent = "Error: Please allow microphone access.";
            alert("Error: Please allow microphone access.");
        }
    } else {
        // Stop recording
        mediaRecorder.stop();
        recording = false;
        recordBtn.classList.remove("recording");
    }
});