# a one way analysis of variance for 2 to 6 groups
p <- jsonlite::fromJSON("params.json", simplifyVector = FALSE)
values <- c()
labels <- c()
for (i in seq_along(p$groups)) {
  g <- as.numeric(unlist(p$groups[[i]]$values))
  values <- c(values, g)
  labels <- c(labels, rep(p$groups[[i]]$name, length(g)))
}
d <- data.frame(value = values, group = factor(labels, levels = unique(labels)))
fit <- aov(value ~ group, data = d)
s <- summary(fit)[[1]]
out <- list(fValue = s[1, "F value"], pValue = s[1, "Pr(>F)"], dfBetween = s[1, "Df"], dfWithin = s[2, "Df"],
            groupMeans = as.list(tapply(d$value, d$group, mean)), alpha = p$alpha, significant = s[1, "Pr(>F)"] < p$alpha)
write(jsonlite::toJSON(out, auto_unbox = TRUE, digits = 6), "out/result.json")
png("out/plot.png", width = 900, height = 600, res = 150, type = "cairo")
boxplot(value ~ group, data = d, col = "#bfdbfe", ylab = "value")
dev.off()
