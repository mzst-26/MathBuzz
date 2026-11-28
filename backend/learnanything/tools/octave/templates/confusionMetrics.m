function confusionMetrics(p)
  % precision, recall and F1 for each class from a confusion matrix (rows true, columns predicted)
  C = p.matrix;
  k = size(C, 1);
  precision = zeros(k, 1); recall = zeros(k, 1); f1 = zeros(k, 1);
  for c = 1:k
    precision(c) = C(c, c) / max(1, sum(C(:, c)));
    recall(c) = C(c, c) / max(1, sum(C(c, :)));
    f1(c) = 2 * precision(c) * recall(c) / max(eps, precision(c) + recall(c));
  end
  figure; bar([precision recall f1]); grid on;
  legend('precision', 'recall', 'F1'); xlabel('class'); title('Per class metrics');
  fprintf('accuracy: %.3f\n', trace(C) / sum(C(:)));
  for c = 1:k
    fprintf('class %d: precision %.3f recall %.3f F1 %.3f\n', c, precision(c), recall(c), f1(c));
  end
end
