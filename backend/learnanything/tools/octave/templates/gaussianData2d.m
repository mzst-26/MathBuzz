function gaussianData2d(p)
  % draws class samples from 2d gaussians with given means and covariances and saves them as csv
  rand('state', p.seed);
  randn('state', p.seed);
  k = size(p.means, 1);
  X = [];
  y = [];
  colours = lines(k);
  figure;
  hold on;
  for c = 1:k
    S = reshape(p.covs(c, :), 2, 2);
    R = chol(S);
    Xc = randn(p.n, 2) * R + p.means(c, :);
    X = [X; Xc];
    y = [y; c * ones(p.n, 1)];
    scatter(Xc(:, 1), Xc(:, 2), 14, colours(c, :), 'filled');
  end
  axis equal; grid on;
  title(sprintf('%d classes, %d points each', k, p.n));
  csvwrite(fullfile('out', 'data.csv'), [X y]);
  fprintf('saved %d rows to data.csv (x1, x2, class)\n', size(X, 1));
end
