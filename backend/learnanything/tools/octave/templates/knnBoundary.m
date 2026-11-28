function knnBoundary(p)
  % the decision regions of k nearest neighbours written out by hand
  [X, y] = la_data(p.dataset, p.n, p.seed);
  [gx, gy] = meshgrid(linspace(min(X(:,1)) - 1, max(X(:,1)) + 1, 110), linspace(min(X(:,2)) - 1, max(X(:,2)) + 1, 110));
  G = [gx(:) gy(:)];
  pred = zeros(size(G, 1), 1);
  for i = 1:size(G, 1)
    d = sum((X - G(i, :)) .^ 2, 2);
    [~, order] = sort(d);
    pred(i) = mode(y(order(1:p.k)));
  end
  figure; hold on;
  contourf(gx, gy, reshape(pred, size(gx)), 0.5:1:max(y) + 0.5, 'LineStyle', 'none');
  colormap(0.55 + 0.45 * lines(max(y)));
  scatter(X(:, 1), X(:, 2), 12, y, 'filled');
  title(sprintf('k nearest neighbours, k = %d', p.k)); grid on;
end
