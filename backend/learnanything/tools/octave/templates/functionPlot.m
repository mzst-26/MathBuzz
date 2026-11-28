function functionPlot(p)
  % plots one of the named functions over a range
  x = linspace(p.xMin, p.xMax, 400);
  switch p.function
    case 'sin', y = sin(x);
    case 'cos', y = cos(x);
    case 'exp', y = exp(x);
    case 'log', y = log(x); y(x <= 0) = NaN;
    case 'sigmoid', y = 1 ./ (1 + exp(-x));
    case 'gaussian', y = exp(-x .^ 2 / 2) / sqrt(2 * pi);
    case 'relu', y = max(0, x);
    case 'tanh', y = tanh(x);
    otherwise, y = x .^ 2;
  end
  figure; plot(x, y, 'LineWidth', 2); grid on;
  title(['y = ' p.function '(x)']);
end
