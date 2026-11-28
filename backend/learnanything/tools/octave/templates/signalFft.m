function signalFft(p)
  % a sum of sine waves with noise and its amplitude spectrum from the fast fourier transform
  randn('state', 1);
  fs = p.sampleRate;
  t = (0:1 / fs:1 - 1 / fs)';
  x = zeros(size(t));
  for i = 1:size(p.components, 1)
    x = x + p.components(i, 2) * sin(2 * pi * p.components(i, 1) * t);
  end
  x = x + p.noise * randn(size(t));
  n = numel(x);
  X = abs(fft(x)) / n * 2;
  f = (0:n - 1) * fs / n;
  half = 1:floor(n / 2);
  figure; plot(t, x); grid on; xlabel('time (s)'); title('Signal');
  figure; stem(f(half), X(half), 'filled'); grid on; xlabel('frequency (Hz)'); title('Amplitude spectrum');
  [~, top] = max(X(half));
  fprintf('strongest frequency: %.1f Hz\n', f(top));
end
