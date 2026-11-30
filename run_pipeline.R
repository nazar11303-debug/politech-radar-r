script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
if (length(script_arg) == 0L) {
  stop("Could not determine the project directory from the --file argument.")
}
project_root <- normalizePath(
  sub("^--file=", "", script_arg[[1]]),
  winslash = "/",
  mustWork = TRUE
)
project_root <- dirname(project_root)
setwd(project_root)

required_packages <- c(
  "rvest", "httr2", "dplyr", "stringr", "lubridate",
  "tidytext", "tibble", "tidyr", "ggplot2"
)
user_library <- Sys.getenv("R_LIBS_USER")
if (!nzchar(user_library)) {
  user_library <- file.path(path.expand("~"), "R", paste0("library-", getRversion()))
}
dir.create(user_library, recursive = TRUE, showWarnings = FALSE)
.libPaths(c(user_library, .libPaths()))

missing_packages <- required_packages[
  !vapply(required_packages, requireNamespace, logical(1), quietly = TRUE)
]
if (length(missing_packages) > 0L) {
  message(
    "Installing missing CRAN packages to the user library: ",
    paste(missing_packages, collapse = ", ")
  )
  install.packages(
    missing_packages,
    lib = user_library,
    repos = "https://cloud.r-project.org"
  )
}

still_missing <- required_packages[
  !vapply(required_packages, requireNamespace, logical(1), quietly = TRUE)
]
if (length(still_missing) > 0L) {
  stop("Required packages could not be installed: ", paste(still_missing, collapse = ", "))
}

script_dir <- file.path(project_root, "scripts")
steps <- c(
  file.path(script_dir, "01_scrape_telegram.R"),
  file.path(script_dir, "02_narrative_analysis.R"),
  file.path(script_dir, "03_visualize.R")
)

for (step in steps) {
  message("\n=== Running ", basename(step), " ===")
  status <- system2(
    file.path(R.home("bin"), "Rscript.exe"),
    args = c("--vanilla", shQuote(step)),
    stdout = "",
    stderr = ""
  )
  if (!identical(status, 0L)) {
    stop("Pipeline step failed: ", basename(step), " (exit status ", status, ").")
  }
}

message("\nPipeline completed successfully.")
