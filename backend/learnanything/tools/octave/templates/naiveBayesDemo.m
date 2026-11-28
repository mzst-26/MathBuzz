function naiveBayesDemo(p)
  % gaussian naive bayes written out by hand on synthetic data, with decision regions and a confusion matrix
  [X, y] = la_data(p.dataset, p.n, p.seed);
  k = max(y);
  mu = zeros(k, 2); sd = zeros(k, 2); prior = zeros(k, 1);
  for c = 1:k
    Xc = X(y == c, :);
    mu(c, :) = mean(Xc);
    sd(c, :) = std(Xc);
    prior(c) = size(Xc, 1) / size(X, 1);
    if strcmp(p.prior, 'uniform')
      prior(c) = 1 / k;
    end
  end
  [gx, gy] = meshgrid(linspace(min(X(:,1)) - 1, max(X(:,1)) + 1, 160), linspace(min(X(:,2)) - 1, max(X(:,2)) + 1, 160));
  G = [gx(:) gy(:)];
  pred = nb_predict(G, mu, sd, prior);
  figure; hold on;
  contourf(gx, gy, reshape(pred, size(gx)), 0.5:1:k + 0.5, 'LineStyle', 'none');
  colormap(0.55 + 0.45 * lines(k));
  scatter(X(:, 1), X(:, 2), 12, y, 'filled');
  title('Gaussian naive Bayes decision regions'); grid on;
  guess = nb_predict(X, mu, sd, prior);
  C = zeros(k);
  for i = 1:numel(y)
    C(y(i), guess(i)) = C(y(i), guess(i)) + 1;
  end
  disp('confusion matrix (rows true class, columns predicted):'); disp(C);
  fprintf('training accuracy: %.3f\n', trace(C) / sum(C(:)));
end

function pred = nb_predict(X, mu, sd, prior)
  k = size(mu, 1);
  logp = zeros(size(X, 1), k);
  for c = 1:k
    z = (X - mu(c, :)) ./ sd(c, :);
    logp(:, c) = log(prior(c)) - sum(log(sd(c, :))) - 0.5 * sum(z .^ 2, 2);
  end
  [~, pred] = max(logp, [], 2);
end
