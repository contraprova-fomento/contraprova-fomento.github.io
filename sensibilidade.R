# Checagem HonestDiD (Rambachan e Roth, 2023), item 6 do plano registrado: magnitudes relativas com Mbar = 0,5.
# Pergunta: o intervalo do efeito médio (k = 0 a 3) ainda exclui zero se o desvio de tendência depois da decisão
# puder chegar à metade do maior desvio observado antes dela?
# Entrada: coeficientes e covariâncias agregados, gravados pelo reestima.py. Saída: um intervalo por resultado.
# Uso: Rscript sensibilidade.R entrada.csv saida.csv
suppressPackageStartupMessages(library(HonestDiD))
a <- commandArgs(trailingOnly = TRUE); d <- read.csv(a[1], colClasses = c(versao = "character")); saida <- NULL
for (g in split(d, paste(d$desfecho, d$instr))) {
  ks <- sort(unique(g$k)); g <- g[order(g$k, g$kj), ]
  stopifnot(nrow(g) == length(ks)^2, all(0:3 %in% ks))
  b <- g$beta[g$kj == ks[1]]; V <- matrix(g$cov, length(ks), byrow = TRUE); V <- (V + t(V)) / 2
  pre <- sum(ks < -1); post <- sum(ks > -1); l <- as.numeric(ks[ks > -1] <= 3) / 4
  o <- constructOriginalCS(b, V, numPrePeriods = pre, numPostPeriods = post, l_vec = l)
  r <- createSensitivityResults_relativeMagnitudes(b, V, numPrePeriods = pre, numPostPeriods = post, l_vec = l, Mbarvec = 0.5)
  saida <- rbind(saida, data.frame(versao = g$versao[1], desfecho = g$desfecho[1], instr = g$instr[1], mbar = 0.5,
                                   lb0 = c(o$lb), ub0 = c(o$ub), lb = c(r$lb), ub = c(r$ub)))
  message(g$desfecho[1], " ", g$instr[1], " ok")
}
write.csv(saida, a[2], row.names = FALSE)
