channels <- c("truexanewsua", "uniannet", "babel", "suspilnenews", "znua_live")
output_file <- file.path("data", "raw_posts.csv")
dir.create(dirname(output_file), recursive = TRUE, showWarnings = FALSE)

clean_telegram_text <- function(text) {
  text <- stringr::str_replace_all(
    text,
    stringr::regex(
      "(?:https?://|www\\.|t\\.me/)[^\\s]+|(?<![@[:alnum:]_])(?:[[:alnum:]-]+\\.)+[[:alpha:]]{2,}(?:/[^\\s]*)?",
      ignore_case = TRUE
    ),
    " "
  )
  text <- stringr::str_replace_all(text, "@[[:alnum:]_]{2,}", " ")
  text <- stringr::str_replace_all(
    text,
    stringr::regex(
      "(?<![[:alnum:]_])(google|youtube|threads|instagram|facebook|tiktok|telegram|viber|приєд\\w*|підпис\\w*|надіслати\\s+новину|надіслати|надішліть|надсилайте|новину|читати|детальніше|джерело|фото|відео)(?![[:alnum:]_])",
      ignore_case = TRUE
    ),
    " "
  )
  text |>
    stringr::str_replace_all("[[:punct:]]+", " ") |>
    stringr::str_squish()
}

make_demo_posts <- function() {
  templates <- c(
    "У парламенті обговорили бюджетні пріоритети та підтримку громад. Експерти очікують детальних пояснень щодо фінансування.",
    "Міжнародні партнери підтвердили нову допомогу Україні. Уряд повідомив про наступні кроки та строки реалізації домовленостей.",
    "У регіонах триває відновлення інфраструктури. Місцева влада оприлюднила дані про роботи, витрати та потреби громад.",
    "Аналітики перевірили заяви посадовців про економіку й ціни. Частина цифр потребує уточнення за першоджерелами.",
    "У новому розслідуванні йдеться про можливі порушення під час закупівель. Відповідальні установи мають надати коментарі.",
    "Оборонний сектор повідомив про зміни у забезпеченні та безпеці. Фахівці наголошують на важливості перевірки офіційних даних.",
    "Європейські представники обговорили подальшу інтеграцію України та спільні рішення. Переговори триватимуть найближчими тижнями.",
    "У мережі поширюють непідтверджене повідомлення про вибори. Перевірка першоджерел не виявила офіційного рішення.",
    "Центральний банк опублікував оновлені показники інфляції та ринку. Економісти пояснили, як читати ці дані.",
    "Медіаорганізації закликали відрізняти факти від маніпуляцій. У повідомленні наведено посилання на документи й відкриті дані."
  )

  set.seed(2026)
  posts <- expand.grid(
    channel = channels,
    day_offset = 0:9,
    post_number = 1:2,
    stringsAsFactors = FALSE
  )
  posts$text <- vapply(seq_len(nrow(posts)), function(i) {
    templates[((i + posts$day_offset[[i]] + posts$post_number[[i]]) - 1L) %% length(templates) + 1L]
  }, character(1))
  posts$date <- as.Date(Sys.Date() - posts$day_offset)
  posts$post_id <- sprintf(
    "demo-%s-%s-%s",
    posts$channel,
    format(posts$date, "%Y%m%d"),
    posts$post_number
  )
  posts$views <- sample(seq(1200, 80000, by = 100), nrow(posts), replace = TRUE)
  posts$source <- "demo"
  posts[c("date", "channel", "post_id", "text", "views", "source")]
}

parse_views <- function(value) {
  if (length(value) == 0L || is.na(value) || !nzchar(value)) {
    return(NA_real_)
  }
  value <- gsub(",", "", trimws(value), fixed = TRUE)
  multiplier <- if (grepl("[Kk]$", value)) {
    1000
  } else if (grepl("[Mm]$", value)) {
    1000000
  } else {
    1
  }
  number <- suppressWarnings(as.numeric(sub("[KkMm]$", "", value)))
  if (is.na(number)) NA_real_ else number * multiplier
}

fetch_channel <- function(channel) {
  page_posts <- list()
  before_id <- NULL

  for (page_number in seq_len(5)) {
    result <- tryCatch({
      request <- httr2::request(paste0("https://t.me/s/", channel)) |>
        httr2::req_user_agent("politech-radar-r/1.0 (public Telegram preview analysis)") |>
        httr2::req_timeout(20) |>
        httr2::req_retry(max_tries = 2, max_seconds = 30)
      if (!is.null(before_id)) {
        request <- httr2::req_url_query(request, before = before_id)
      }
      response <- httr2::req_perform(request)
      httr2::resp_check_status(response)
      document <- rvest::read_html(httr2::resp_body_string(response))
      messages <- rvest::html_elements(document, ".tgme_widget_message")

      rows <- lapply(messages, function(message) {
        text <- rvest::html_text2(rvest::html_element(message, ".tgme_widget_message_text"))
        text <- clean_telegram_text(text)
        post_path <- rvest::html_attr(message, "data-post")
        timestamp <- rvest::html_attr(rvest::html_element(message, "time"), "datetime")
        views <- rvest::html_text2(rvest::html_element(message, ".tgme_widget_message_views"))

        if (is.na(text) || !nzchar(trimws(text)) || is.na(post_path) || is.na(timestamp)) {
          return(NULL)
        }

        post_date <- suppressWarnings(lubridate::ymd_hms(timestamp, tz = "UTC", quiet = TRUE))
        if (is.na(post_date)) {
          return(NULL)
        }

        data.frame(
          date = as.Date(post_date),
          channel = channel,
          post_id = sub("^.*/", "", post_path),
          text = trimws(text),
          views = parse_views(views),
          source = "telegram",
          stringsAsFactors = FALSE
        )
      })
      dplyr::bind_rows(Filter(Negate(is.null), rows))
    }, error = function(error) {
      if (page_number == 1L) {
        stop(error)
      }
      warning(
        sprintf("Could not fetch page %s for %s: %s", page_number, channel, conditionMessage(error)),
        call. = FALSE
      )
      data.frame()
    })

    if (nrow(result) == 0L) {
      break
    }
    page_posts[[length(page_posts) + 1L]] <- result
    numeric_ids <- suppressWarnings(as.numeric(result$post_id))
    numeric_ids <- numeric_ids[!is.na(numeric_ids)]
    if (page_number == 5L || length(numeric_ids) == 0L) {
      break
    }
    next_before_id <- min(numeric_ids)
    if (identical(as.character(next_before_id), as.character(before_id))) {
      break
    }
    before_id <- next_before_id
    Sys.sleep(1)
  }

  dplyr::bind_rows(page_posts) |>
    dplyr::distinct(post_id, .keep_all = TRUE)
}

demo_mode <- identical(Sys.getenv("TELEGRAM_DEMO_MODE"), "1")
posts <- data.frame()

if (demo_mode) {
  message("TELEGRAM_DEMO_MODE=1: generating clearly labelled demo data.")
  posts <- make_demo_posts()
} else {
  collected <- lapply(channels, function(channel) {
    message("Fetching public preview: ", channel)
    result <- tryCatch(
      fetch_channel(channel),
      error = function(error) {
        warning(
          sprintf("Could not fetch %s: %s", channel, conditionMessage(error)),
          call. = FALSE
        )
        data.frame()
      }
    )
    Sys.sleep(1)
    result
  })
  posts <- dplyr::bind_rows(collected)
  if (nrow(posts) == 0L) {
    warning("No Telegram posts were retrieved; using labelled demo data.", call. = FALSE)
    posts <- make_demo_posts()
  }
}

utils::write.csv(posts, output_file, row.names = FALSE, na = "")
message(sprintf("Saved %s posts to %s (%s).", nrow(posts), output_file, unique(posts$source)[[1]]))
