import numpy as np
from scipy.io import wavfile
from scipy.signal import resample

def downsample_mono(wav_path, target_rate=16000):
    """
    Lit un fichier WAV et le convertit en mono avec un taux d'échantillonnage donné.
    """
    rate, data = wavfile.read(wav_path)
    
    # Convertir en float32 si nécessaire
    if data.dtype != np.float32:
        data = data.astype(np.float32) / np.iinfo(data.dtype).max

    # Si stereo, convertir en mono
    if len(data.shape) > 1 and data.shape[1] > 1:
        data = np.mean(data, axis=1)

    # Si la fréquence est différente de target_rate, faire un resample
    if rate != target_rate:
        num_samples = int(len(data) * target_rate / rate)
        data = resample(data, num_samples)
        rate = target_rate

    return rate, data


def envelope(signal, rate, threshold=0.02):
    """
    Calcule un masque basé sur l'enveloppe du signal pour enlever le silence.
    """
    # Calculer la valeur absolue et filtrer avec une fenêtre glissante
    mask = []
    window_size = int(rate / 20)  # 50 ms
    signal_abs = np.abs(signal)
    
    # Moyenne glissante
    env = np.convolve(signal_abs, np.ones(window_size)/window_size, mode='same')
    
    # Masque pour les valeurs au-dessus du seuil
    mask = env > threshold
    
    return mask, env
