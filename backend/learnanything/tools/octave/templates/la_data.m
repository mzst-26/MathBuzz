function [X, y] = la_data(name, n, seed)
  % small synthetic datasets for the demos, never real coursework data
  rand('state', seed);
  randn('state', seed);
  switch name
    case 'twoBlobs'
      X = [randn(n, 2) * 0.8 + [1.5 1.5]; randn(n, 2) * 0.8 + [-1.5 -1.0]];
      y = [ones(n, 1); 2 * ones(n, 1)];
    case 'threeBlobs'
      X = [randn(n, 2) * 0.6 + [0 2.2]; randn(n, 2) * 0.6 + [-2 -1]; randn(n, 2) * 0.6 + [2 -1]];
      y = [ones(n, 1); 2 * ones(n, 1); 3 * ones(n, 1)];
    case 'elongated'
      A = [1.6 0.9; 0.9 0.7];
      X = [randn(n, 2) * A + [0 1.5]; randn(n, 2) * A + [0 -1.5]];
      y = [ones(n, 1); 2 * ones(n, 1)];
    otherwise
      t = linspace(0, pi, n)';
      X = [[cos(t) sin(t)] + randn(n, 2) * 0.12; [1 - cos(t) 0.5 - sin(t)] + randn(n, 2) * 0.12];
      y = [ones(n, 1); 2 * ones(n, 1)];
  end
end
