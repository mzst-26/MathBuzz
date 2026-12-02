# a one sample, two sample or paired t test from the numbers in params.json
p <- jsonlite::fromJSON("params.json", simplifyVector = FALSE)
x <- as.numeric(unlist(p$x))
y <- as.numeric(unlist(p$y))
if (length(y) > 0) {
  res <- t.test(x, y, alternative = p$alternative, paired = isTRUE(p$paired), conf.level = 1 - p$alpha)
} else {
  res <- t.test(x, mu = p$mu, alternative = p$alternative, conf.level = 1 - p$alpha)
}
out <- list(method = res$method, statistic = unname(res$statistic), df = unname(res$parameter),
            pValue = res$p.value, confidenceInterval = as.numeric(res$conf.int),
            estimate = as.numeric(res$estimate), alpha = p$alpha, significant = res$p.value < p$alpha)
write(jsonlite::toJSON(out, auto_unbox = TRUE, digits = 6), "out/result.json")
png("out/plot.png", width = 900, height = 600, res = 150, type = "cairo")
if (length(y) > 0) {
  boxplot(list(first = x, second = y), col = c("#bfdbfe", "#bbf7d0"), ylab = "value")
} else {
  boxplot(x, col = "#bfdbfe", ylab = "value")
  abline(h = p$mu, col = "#b91c1c", lty = 2)
}
dev.off()
