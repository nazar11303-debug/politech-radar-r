input_file <- file.path("data", "raw_posts.csv")
report_file <- file.path("output", "narrative_report.csv")
plot_dir <- file.path("output", "plots")
dir.create(plot_dir, recursive = TRUE, showWarnings = FALSE)

if (!file.exists(input_file) || !file.exists(report_file)) {
  stop("Run scripts/01_scrape_telegram.R and scripts/02_narrative_analysis.R first.")
}

posts <- utils::read.csv(input_file, stringsAsFactors = FALSE, fileEncoding = "UTF-8")
report <- utils::read.csv(report_file, stringsAsFactors = FALSE, fileEncoding = "UTF-8")
posts$date <- as.Date(posts$date)
report$date <- as.Date(report$date)

dark_theme <- ggplot2::theme_minimal(base_size = 12) +
  ggplot2::theme(
    plot.background = ggplot2::element_rect(fill = "#101820", colour = NA),
    panel.background = ggplot2::element_rect(fill = "#101820", colour = NA),
    panel.grid.major = ggplot2::element_line(colour = "#2A3945", linewidth = 0.35),
    panel.grid.minor = ggplot2::element_blank(),
    text = ggplot2::element_text(colour = "#E8EEF2"),
    axis.text = ggplot2::element_text(colour = "#C3D0D9"),
    axis.title = ggplot2::element_text(colour = "#E8EEF2"),
    plot.title = ggplot2::element_text(face = "bold", colour = "#FFFFFF"),
    plot.subtitle = ggplot2::element_text(colour = "#AFC0CC"),
    legend.background = ggplot2::element_rect(fill = "#101820", colour = NA),
    legend.title = ggplot2::element_text(colour = "#E8EEF2"),
    legend.text = ggplot2::element_text(colour = "#C3D0D9")
  )

term_data <- report |>
  dplyr::filter(report_type == "term") |>
  dplyr::slice_max(order_by = count, n = 15, with_ties = FALSE)

if (nrow(term_data) == 0L) {
  term_data <- data.frame(item = "немає даних", count = 0L)
}
term_data$item <- factor(term_data$item, levels = term_data$item[order(term_data$count)])

top_terms_plot <- ggplot2::ggplot(term_data, ggplot2::aes(x = item, y = count)) +
  ggplot2::geom_col(fill = "#38BDF8", width = 0.72) +
  ggplot2::coord_flip() +
  ggplot2::labs(
    title = "Top terms in the information space",
    subtitle = "Most frequent Ukrainian terms after stop-word removal",
    x = NULL,
    y = "Occurrences"
  ) +
  dark_theme

frame_data <- report |>
  dplyr::filter(report_type == "frame_by_channel")

if (nrow(frame_data) == 0L) {
  frame_data <- data.frame(channel = "no matches", item = "no frames", count = 0L)
}

frames_plot <- ggplot2::ggplot(
  frame_data,
  ggplot2::aes(x = channel, y = count, fill = item)
) +
  ggplot2::geom_col(position = "dodge", width = 0.78) +
  ggplot2::scale_fill_brewer(palette = "Set2", name = "Narrative frame") +
  ggplot2::labs(
    title = "Narrative frames by channel",
    subtitle = "Posts may match more than one frame",
    x = NULL,
    y = "Posts mentioning frame"
  ) +
  ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 25, hjust = 1)) +
  dark_theme

posts_by_day <- posts |>
  dplyr::count(date, name = "count") |>
  dplyr::mutate(series = "All posts")
frames_by_day <- report |>
  dplyr::filter(report_type == "frame_by_day") |>
  dplyr::group_by(date) |>
  dplyr::summarise(count = sum(count), .groups = "drop") |>
  dplyr::mutate(series = "Key-frame mentions")
timeline_data <- dplyr::bind_rows(posts_by_day, frames_by_day)

timeline_plot <- ggplot2::ggplot(
  timeline_data,
  ggplot2::aes(x = date, y = count, colour = series)
) 
if (dplyr::n_distinct(timeline_data$date) > 1L) {
  timeline_plot <- timeline_plot + ggplot2::geom_line(linewidth = 1)
}
timeline_plot <- timeline_plot +
  ggplot2::geom_point(size = 2) +
  ggplot2::scale_colour_manual(
    values = c("All posts" = "#38BDF8", "Key-frame mentions" = "#FBBF24"),
    name = NULL
  ) +
  ggplot2::labs(
    title = "Posting and topic intensity over time",
    subtitle = "Daily post volume compared with posts matching key narrative frames",
    x = "Date",
    y = "Posts / mentions"
  ) +
  dark_theme

ggplot2::ggsave(
  file.path(plot_dir, "top_terms.png"),
  top_terms_plot,
  width = 10,
  height = 7,
  dpi = 300,
  bg = "#101820"
)
ggplot2::ggsave(
  file.path(plot_dir, "frames_by_channel.png"),
  frames_plot,
  width = 12,
  height = 7,
  dpi = 300,
  bg = "#101820"
)
ggplot2::ggsave(
  file.path(plot_dir, "mentions_timeline.png"),
  timeline_plot,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "#101820"
)
message("Saved 3 plots to ", plot_dir, ".")
