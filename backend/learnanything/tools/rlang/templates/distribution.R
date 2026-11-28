# a probability distribution with the chance of a value at or below q
p <- jsonlite::fromJSON("params.json", simplifyVector = FALSE)
q <- p$q
png("out/plot.png", width = 900, height = 600, res = 150, type = "cairo")
if (p$distribution == "normal") {
  prob <- pnorm(q, p$mean, p$sd)
  x <- seq(p$mean - 4 * p$sd, p$mean + 4 * p$sd, length.out = 400)
  plot(x, dnorm(x, p$mean, p$sd), type = "l", lwd = 2, col = "#1d4ed8", ylab = "density", xlab = "x")
  inside <- x <= q
  polygon(c(x[inside], q, min(x)), c(dnorm(x[inside], p$mean, p$sd), 0, 0), col = "#bfdbfe", border = NA)
} else if (p$distribution == "binomial") {
  prob <- pbinom(q, p$n, p$prob)
  k <- 0:p$n
  barplot(dbinom(k, p$n, p$prob), names.arg = k, col = ifelse(k <= q, "#93c5fd", "#e2e8f0"), ylab = "probability")
} else {
  prob <- ppois(q, p$lambda)
  k <- 0:max(20, ceiling(p$lambda * 3))
  barplot(dpois(k, p$lambda), names.arg = k, col = ifelse(k <= q, "#93c5fd", "#e2e8f0"), ylab = "probability")
}
dev.off()
out <- list(distribution = p$distribution, q = q, probabilityAtOrBelow = prob, probabilityAbove = 1 - prob)
write(jsonlite::toJSON(out, auto_unbox = TRUE, digits = 6), "out/result.json")
