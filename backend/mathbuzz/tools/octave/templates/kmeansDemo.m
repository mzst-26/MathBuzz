function kmeansDemo(p)
  % k-means written out by hand (assign, then update) with an elbow plot of the within-cluster sum of squares
  [X, ~] = la_data(p.dataset, p.n, p.seed);
  [labels, C, wss] = km(X, p.k, p.iterations);
  figure; hold on;
  scatter(X(:, 1), X(:, 2), 14, labels, 'filled');
  plot(C(:, 1), C(:, 2), 'kx', 'MarkerSize', 14, 'LineWidth', 3);
  title(sprintf('k-means with k = %d', p.k)); grid on;
  ks = 1:p.maxK;
  w = zeros(size(ks));
  for i = ks
    [~, ~, w(i)] = km(X, i, p.iterations);
  end
  figure;
  plot(ks, w, '-o', 'LineWidth', 2); grid on;
  xlabel('k'); ylabel('within-cluster sum of squares'); title('Elbow plot');
  fprintf('k = %d: within-cluster sum of squares %.2f\n', p.k, wss);
end

function [labels, C, wss] = km(X, k, iterations)
  C = X(round(linspace(1, size(X, 1), k)), :);
  for it = 1:iterations
    D = zeros(size(X, 1), k);
    for j = 1:k
      D(:, j) = sum((X - C(j, :)) .^ 2, 2);
    end
    [d, labels] = min(D, [], 2);
    for j = 1:k
      if any(labels == j)
        C(j, :) = mean(X(labels == j, :), 1);
      end
    end
  end
  wss = sum(d);
end
