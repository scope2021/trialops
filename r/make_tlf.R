#!/usr/bin/env Rscript
# TLF-style tables from the ADaM-lite ADSL written by trialops.
# Base R only so this runs without tidyverse.

args <- commandArgs(trailingOnly = TRUE)
outdir <- if (length(args) >= 1) args[[1]] else "out"
adsl_path <- file.path(outdir, "adsl.csv")
if (!file.exists(adsl_path)) {
  stop("adsl.csv not found in ", outdir)
}

adsl <- read.csv(adsl_path, stringsAsFactors = FALSE, check.names = FALSE)
if (!"RANDFL" %in% names(adsl)) {
  stop("adsl.csv missing RANDFL")
}

yn <- function(x) toupper(as.character(x)) == "Y"
rand <- adsl[yn(adsl$RANDFL), , drop = FALSE]

# ARM order: protocol order as it appears among randomized subjects,
# then any remaining randomized ARM values.
# Protocol order: Experimental before Control when those labels are present.
preferred <- c("Experimental", "Control")
arm_levels <- unique(rand$ARM)
arm_levels <- c(intersect(preferred, arm_levels), setdiff(arm_levels, preferred))

pct <- function(k, n) {
  if (is.na(n) || n == 0) {
    sprintf("%d", k)
  } else {
    sprintf("%d (%0.1f%%)", k, 100 * k / n)
  }
}

mean_sd <- function(x) {
  x <- suppressWarnings(as.numeric(x))
  x <- x[is.finite(x)]
  if (length(x) == 0) return("—")
  sprintf("%0.1f (%0.1f)", mean(x), stats::sd(x))
}

med_rng <- function(x) {
  x <- suppressWarnings(as.numeric(x))
  x <- x[is.finite(x)]
  if (length(x) == 0) return("—")
  sprintf("%0.1f (%0.0f, %0.0f)", stats::median(x), min(x), max(x))
}

n_col <- function(arm) {
  if (identical(arm, "Total")) nrow(rand) else sum(rand$ARM == arm)
}

subset_arm <- function(arm) {
  if (identical(arm, "Total")) rand else rand[rand$ARM == arm, , drop = FALSE]
}

cols <- c(arm_levels, "Total")
header_n <- vapply(cols, n_col, integer(1))
header <- paste0(cols, " (N=", header_n, ")")

pad <- function(x, width, right = FALSE) {
  x <- as.character(x)
  if (right) {
    sprintf(paste0("%", width, "s"), x)
  } else {
    sprintf(paste0("%-", width, "s"), x)
  }
}

build_table <- function(stub, cells, col_headers) {
  # stub: character vector of row labels
  # cells: matrix character, nrow = length(stub), ncol = length(col_headers)
  stub_w <- max(nchar(c("  ", stub)))
  col_w <- pmax(nchar(col_headers), apply(cells, 2, function(z) max(nchar(z))))
  col_w <- pmax(col_w, 12)
  rule <- paste0(
    strrep("-", stub_w),
    paste(vapply(col_w, function(w) paste0("  ", strrep("-", w)), character(1)), collapse = "")
  )
  head <- paste0(
    pad("", stub_w),
    paste(mapply(function(h, w) paste0("  ", pad(h, w)), col_headers, col_w), collapse = "")
  )
  body <- vapply(seq_along(stub), function(i) {
    paste0(
      pad(stub[i], stub_w),
      paste(mapply(function(v, w) paste0("  ", pad(v, w, right = TRUE)), cells[i, ], col_w), collapse = "")
    )
  }, character(1))
  c(head, rule, body)
}

# ----- 14.1.1 Demographics -----
stub <- c(
  "Age (years)",
  "  n",
  "  Mean (SD)",
  "  Median (Min, Max)",
  "Sex, n (%)",
  "  Female",
  "  Male",
  "ECOG performance status, n (%)",
  "  0",
  "  1",
  "  >=2"
)
cells <- matrix("", nrow = length(stub), ncol = length(cols))
for (j in seq_along(cols)) {
  d <- subset_arm(cols[j])
  n <- nrow(d)
  cells[1, j] <- ""
  cells[2, j] <- as.character(n)
  cells[3, j] <- mean_sd(d$AGE)
  cells[4, j] <- med_rng(d$AGE)
  cells[5, j] <- ""
  cells[6, j] <- pct(sum(d$SEX == "F"), n)
  cells[7, j] <- pct(sum(d$SEX == "M"), n)
  cells[8, j] <- ""
  ecog <- suppressWarnings(as.integer(d$ECOG))
  cells[9, j] <- pct(sum(ecog == 0, na.rm = TRUE), n)
  cells[10, j] <- pct(sum(ecog == 1, na.rm = TRUE), n)
  cells[11, j] <- pct(sum(ecog >= 2, na.rm = TRUE), n)
}

demo_body <- build_table(stub, cells, header)
demo <- c(
  "Table 14.1.1  Demographics and Baseline Characteristics",
  "Population: Randomized subjects (RANDFL = Y)",
  "Source: out/adsl.csv  (ADaM-lite; synthetic)",
  "",
  demo_body,
  "",
  "Percentages are of the column N. Age is in years. ECOG 1+ stratum maps ECOG 1 (eligible) or higher.",
  "This table is generated from synthetic data and is not a CSR output."
)
writeLines(demo, file.path(outdir, "tlf_demog.md"))

# ----- 14.1.2 Disposition -----
n_scr <- nrow(adsl)
n_rand <- nrow(rand)
n_fail <- n_scr - n_rand

# Screened is not by ARM (assignment happens after eligibility).
disp_stub <- c(
  "Screened",
  "Not randomized",
  "  Screen failure",
  "Randomized",
  "Safety population (SAFFL = Y)"
)

disp_cols <- c(arm_levels, "Total")
disp_header_n <- vapply(disp_cols, function(a) {
  if (identical(a, "Total")) n_scr else sum(rand$ARM == a)
}, integer(1))
disp_header <- paste0(disp_cols, " (N=", disp_header_n, ")")

# For screened / screen-fail, only Total is meaningful; arm columns get "—".
disp_cells <- matrix("", nrow = length(disp_stub), ncol = length(disp_cols))
for (j in seq_along(disp_cols)) {
  is_total <- identical(disp_cols[j], "Total")
  if (is_total) {
    d_all <- adsl
    d_rand <- rand
  } else {
    d_all <- rand[rand$ARM == disp_cols[j], , drop = FALSE]
    d_rand <- d_all
  }
  n_r <- nrow(d_rand)
  n_saf <- sum(yn(d_rand$SAFFL))
  if (is_total) {
    disp_cells[1, j] <- as.character(n_scr)
    disp_cells[2, j] <- as.character(n_fail)
    disp_cells[3, j] <- as.character(n_fail)
  } else {
    disp_cells[1, j] <- "—"
    disp_cells[2, j] <- "—"
    disp_cells[3, j] <- "—"
  }
  disp_cells[4, j] <- as.character(n_r)
  disp_cells[5, j] <- as.character(n_saf)
}

disp_body <- build_table(disp_stub, disp_cells, disp_header)
disp <- c(
  "Table 14.1.2  Subject Disposition",
  "Population: All screened subjects",
  "Source: out/adsl.csv  (ADaM-lite; synthetic)",
  "",
  disp_body,
  "",
  "Randomization is 2:1 experimental:control, stratified by ECOG (0 vs 1+), block size 6.",
  "Screened and screen-failure counts are not split by ARM; ARM is assigned only after eligibility.",
  "SAFFL is set to Y for randomized subjects in this kernel (no exposure dataset is produced).",
  "This table is generated from synthetic data and is not a CSR output."
)
writeLines(disp, file.path(outdir, "tlf_disposition.md"))

cat("Wrote ", file.path(outdir, "tlf_demog.md"), "\n", sep = "")
cat("Wrote ", file.path(outdir, "tlf_disposition.md"), "\n", sep = "")
