function pcaDemo(p)
  % principal component analysis from the eigenvectors of the covariance matrix, with a scree plot
  rand('state', p.seed); randn('state', p.seed);
  A = [2.0 0.0 0.0; 1.2 0.6 0.0; 0.4 0.3 0.25];
  X = randn(p.n, 3) * A';
  Xc = X - mean(X);
  [V, D] = eig(cov(Xc));
  [vals, order] = sort(diag(D), 'descend');
  V = V(:, order);
  explained = vals / sum(vals);
  figure; bar(explained); grid on; xlabel('component'); ylabel('share of variance'); title('Scree plot');
  Y = Xc * V(:, 1:p.components);
  figure;
  if p.components == 1
    plot(Y, zeros(size(Y)), '.');
  else
    scatter(Y(:, 1), Y(:, 2), 12, 'filled');
  end
  grid on; title(sprintf('Data projected on %d component(s)', p.components));
  fprintf('explained variance: %s\n', mat2str(explained', 3));
end
