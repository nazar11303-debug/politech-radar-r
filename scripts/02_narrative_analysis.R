input_file <- file.path("data", "raw_posts.csv")
output_file <- file.path("output", "narrative_report.csv")
dir.create(dirname(output_file), recursive = TRUE, showWarnings = FALSE)

if (!file.exists(input_file)) {
  stop("Input file not found: ", input_file, ". Run scripts/01_scrape_telegram.R first.")
}

posts <- utils::read.csv(input_file, stringsAsFactors = FALSE, fileEncoding = "UTF-8")
required_columns <- c("date", "channel", "post_id", "text", "views")
missing_columns <- setdiff(required_columns, names(posts))
if (length(missing_columns) > 0L) {
  stop("Input is missing required columns: ", paste(missing_columns, collapse = ", "))
}

posts$date <- as.Date(posts$date)
posts$text[is.na(posts$text)] <- ""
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
posts$text <- clean_telegram_text(posts$text)

stop_words <- c(
  "а", "аби", "або", "адже", "але", "аж", "без", "би", "був", "була", "було",
  "буде", "будуть", "були", "бути", "в", "вам", "вас", "ваш", "ваша", "ваше",
  "ваші", "вже", "ви", "від", "він", "вона", "вони", "воно", "все", "всім",
  "всіх", "для", "до", "же", "з", "за", "зі", "і", "із", "й", "її", "їм",
  "їх", "їхній", "його", "коли", "крізь", "ледве", "між", "ми", "мене", "мені",
  "ми", "мого", "може", "можуть", "моя", "моє", "мої", "на", "над", "нам",
  "нами", "наш", "наша", "наше", "наші", "не", "нема", "нею", "ні", "ніби",
  "ніж", "нього", "нього", "ну", "о", "об", "однак", "один", "одна", "одне",
  "одні", "одного", "однієї", "одних", "ось", "по", "під", "після", "при",
  "про", "сам", "сама", "саме", "самі", "свої", "свій", "себе", "собі", "та",
  "так", "також", "там", "те", "тебе", "теж", "ті", "тільки", "то", "того",
  "тоді", "той", "тому", "тут", "у", "усе", "усі", "хоч", "хоча", "це", "цей",
  "ця", "ці", "чи", "через", "що", "щоб", "як", "яка", "яке", "які", "який",
  "якого", "якої", "яких", "якщо", "їх", "р", "тис", "млн", "млрд",
  "что", "из", "как", "может", "это", "для", "или", "при", "уже", "все",
  "так", "его", "они", "было", "будет", "после", "более", "также", "только",
  "если", "когда", "через", "потому",
  "google", "youtube", "threads", "instagram", "facebook", "tiktok", "telegram", "viber",
  "приєднатися", "приєднуйтесь", "підписатися", "підписуйтесь", "підписуйся",
  "надіслати", "надішліть", "надсилайте", "новину", "читати", "детальніше",
  "джерело", "фото", "відео"
)

frames <- data.frame(
  frame = c(
    "безпека_оборона", "влада_вибори", "корупція_розслідування",
    "міжнародна_підтримка", "економіка_бюджет", "медіа_дезінформація"
  ),
  pattern = c(
    "безпек|оборон|військ|армі|фронт",
    "влад|уряд|парламент|вибор|посадов",
    "корупц|розслідуван|закупів|порушенн",
    "міжнародн|партнер|європ|єс|допомог|інтеграц",
    "економік|бюджет|цін|інфляц|фінансуван|банк",
    "медіа|фейк|дезінформац|маніпуляц|першоджерел"
  ),
  stringsAsFactors = FALSE
)

tokens <- tibble::tibble(
  post_id = posts$post_id,
  date = posts$date,
  channel = posts$channel,
  text = posts$text
) |>
  tidytext::unnest_tokens(word, text, token = "words") |>
  dplyr::mutate(word = stringr::str_to_lower(word)) |>
  dplyr::filter(
    stringr::str_detect(word, "[[:alpha:]]"),
    !word %in% stop_words,
    stringr::str_length(word) > 1
  )

top_terms <- tokens |>
  dplyr::count(word, sort = TRUE, name = "count") |>
  dplyr::slice_head(n = 100) |>
  dplyr::transmute(
    report_type = "term",
    date = NA_character_,
    channel = "all",
    item = word,
    count = count
  )

bigrams <- tibble::tibble(
  post_id = posts$post_id,
  date = posts$date,
  channel = posts$channel,
  text = posts$text
) |>
  tidytext::unnest_tokens(bigram, text, token = "ngrams", n = 2) |>
  tidyr::separate(bigram, into = c("word1", "word2"), sep = " ", fill = "right") |>
  dplyr::mutate(
    word1 = stringr::str_to_lower(word1),
    word2 = stringr::str_to_lower(word2)
  ) |>
  dplyr::filter(
    !is.na(word2),
    !word1 %in% stop_words,
    !word2 %in% stop_words,
    stringr::str_detect(word1, "[[:alpha:]]"),
    stringr::str_detect(word2, "[[:alpha:]]")
  ) |>
  dplyr::count(word1, word2, sort = TRUE, name = "count") |>
  dplyr::slice_head(n = 100) |>
  dplyr::transmute(
    report_type = "bigram",
    date = NA_character_,
    channel = "all",
    item = paste(word1, word2),
    count = count
  )

frame_mentions <- lapply(seq_len(nrow(frames)), function(i) {
  matching_posts <- posts[stringr::str_detect(
    stringr::str_to_lower(posts$text),
    stringr::regex(frames$pattern[[i]])
  ), , drop = FALSE]
  if (nrow(matching_posts) == 0L) {
    return(data.frame())
  }
  matching_posts$frame <- frames$frame[[i]]
  matching_posts
}) |>
  dplyr::bind_rows()

if (nrow(frame_mentions) > 0L) {
  frame_by_channel <- frame_mentions |>
    dplyr::count(channel, frame, name = "count") |>
    dplyr::transmute(
      report_type = "frame_by_channel",
      date = NA_character_,
      channel = channel,
      item = frame,
      count = count
    )
  frame_by_day <- frame_mentions |>
    dplyr::count(date, frame, name = "count") |>
    dplyr::transmute(
      report_type = "frame_by_day",
      date = as.character(date),
      channel = "all",
      item = frame,
      count = count
    )
} else {
  frame_by_channel <- data.frame()
  frame_by_day <- data.frame()
}

report <- dplyr::bind_rows(top_terms, bigrams, frame_by_channel, frame_by_day) |>
  dplyr::mutate(count = as.integer(count)) |>
  dplyr::arrange(report_type, date, channel, dplyr::desc(count), item)

utils::write.csv(report, output_file, row.names = FALSE, na = "")
message(sprintf(
  "Saved %s narrative summary rows to %s.",
  nrow(report),
  output_file
))
