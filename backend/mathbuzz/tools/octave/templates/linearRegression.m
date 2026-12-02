function linearRegression(p)
  % least squares polynomial fit of noisy data with the residual plot
  rand('state', p.seed); randn('state', p.seed);
  x = linspace(-3, 3, p.n)';
  y = 0.5 * x .^ 2 - x + 1 + p.noise * randn(p.n, 1);
  c = polyfit(x, y, p.degree);
  fit = polyval(c, x);
  figure; hold on;
  plot(x, y, 'o');
  xs = linspace(-3, 3, 200);
  plot(xs, polyval(c, xs), 'LineWidth', 2);
  grid on; title(sprintf('Degree %d least squares fit', p.degree));
  figure; stem(x, y - fit); grid on; title('Residuals');
  fprintf('coefficients (highest power first): %s\n', mat2str(c, 4));
  fprintf('mean squared error: %.4f\n', mean((y - fit) .^ 2));
end
