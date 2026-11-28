function gmmDemo(p)
  % a gaussian mixture fitted by expectation maximisation written out by hand, with density contours
  [X, ~] = la_data(p.dataset, p.n, p.seed);
  [n, d] = size(X);
  k = p.k;
  mu = X(round(linspace(1, n, k)), :);
  S = repmat(cov(X), [1 1 k]);
  w = ones(1, k) / k;
  loglik = zeros(p.iterations, 1);
  for it = 1:p.iterations
    R = zeros(n, k);
    for j = 1:k
      R(:, j) = w(j) * gauss(X, mu(j, :), S(:, :, j));
    end
    total = sum(R, 2);
    loglik(it) = sum(log(total));
    R = R ./ total;
    for j = 1:k
      nj = sum(R(:, j));
      w(j) = nj / n;
      mu(j, :) = (R(:, j)' * X) / nj;
      Z = X - mu(j, :);
      Sj = (Z .* R(:, j))' * Z / nj + p.regularisation * eye(d);
      if strcmp(p.covType, 'diagonal')
        Sj = diag(diag(Sj));
      end
      S(:, :, j) = Sj;
    end
  end
  [gx, gy] = meshgrid(linspace(min(X(:,1)) - 1, max(X(:,1)) + 1, 120), linspace(min(X(:,2)) - 1, max(X(:,2)) + 1, 120));
  G = [gx(:) gy(:)];
  dens = zeros(size(G, 1), 1);
  for j = 1:k
    dens = dens + w(j) * gauss(G, mu(j, :), S(:, :, j));
  end
  figure; hold on;
  scatter(X(:, 1), X(:, 2), 10, [0.4 0.4 0.4], 'filled');
  contour(gx, gy, reshape(dens, size(gx)), 12, 'LineWidth', 1.2);
  plot(mu(:, 1), mu(:, 2), 'r+', 'MarkerSize', 14, 'LineWidth', 3);
  title(sprintf('Gaussian mixture, k = %d, %s covariance', k, p.covType)); grid on;
  figure; plot(loglik, '-o'); grid on; xlabel('iteration'); ylabel('log likelihood'); title('EM progress');
  fprintf('final log likelihood %.3f\n', loglik(end));
  disp('mixing weights:'); disp(w);
end

function v = gauss(X, m, S)
  d = size(X, 2);
  Z = X - m;
  v = exp(-0.5 * sum((Z / S) .* Z, 2)) / sqrt((2 * pi) ^ d * det(S));
end
