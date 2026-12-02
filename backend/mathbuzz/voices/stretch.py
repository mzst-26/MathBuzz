#change the speed of speech without changing its pitch, WSOLA (waveform similarity overlap add) in plain numpy
import numpy as np


#a periodic hann window, its halves sum to 1 at 50 percent overlap
def hannWindow(size):
    n = np.arange(size)
    window = 0.5 - 0.5 * np.cos(2 * np.pi * n / size)
    return window.astype(np.float32)


#return x played rate times faster (rate above 1 is shorter) at the same pitch, as float32
def timeStretch(x, rate, sampleRate=24000):
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    if not np.isfinite(rate) or rate <= 0:
        #rule 0: a bad rate is a programming error, the callers clamp the speed first
        raise ValueError("rate must be a positive number")
    #frames of 40 ms overlap added at a fixed output hop of half a frame
    win = max(64, int(sampleRate * 0.04)) // 2 * 2
    hop = win // 2
    tol = win // 4
    if abs(rate - 1.0) < 0.01 or not len(x):
        return x.copy()
    #very short sounds are stretched padded with silence, then cut to the expected length
    if len(x) < 2 * win:
        padded = np.concatenate([x, np.zeros(2 * win - len(x), np.float32)])
        stretched = timeStretch(padded, rate, sampleRate)
        return stretched[:round(len(x) / rate)]
    hopIn = hop * rate
    window = hannWindow(win)
    xp = np.concatenate([np.zeros(tol, np.float32), x, np.zeros(win + 2 * tol + hop, np.float32)])
    outLen = round(len(x) / rate)
    y = np.zeros(outLen + 2 * win, np.float32)
    weights = np.zeros_like(y)
    frames = int(np.ceil(len(x) / hopIn)) + 1
    delta = 0
    for k in range(frames):
        a = int(k * hopIn) + tol + delta
        if a + win > len(xp):
            break
        o = k * hop
        if o + win > len(y):
            break
        y[o:o + win] += xp[a:a + win] * window
        weights[o:o + win] += window
        #the next frame moves by up to a quarter frame to where it best matches the natural continuation
        natural = xp[a + hop:a + hop + win]
        nextStart = int((k + 1) * hopIn) + tol
        segment = xp[nextStart - tol:nextStart + tol + win]
        if len(natural) < win or len(segment) < 2 * tol + win:
            break
        corr = np.correlate(segment, natural, mode="valid")
        delta = int(np.argmax(corr)) - tol
    out = y[:outLen] / np.maximum(weights[:outLen], 1e-3)
    return np.clip(out, -1.0, 1.0).astype(np.float32)
