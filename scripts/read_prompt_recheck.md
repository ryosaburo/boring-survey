# 柱状図を画像から読む手順（読み手のサブエージェントに渡す）

You are reading Japanese borehole logs (ボーリング柱状図) from images alone, to turn them into structured data.

Your files: the rows of `/home/kai/boring-survey/data/derived/read_queue_sonnet.csv` whose `group` equals your group number.
Each row has the original PDF name (`file`), its class (A/B/C), and `images` (300 dpi PNG renders, `;`-separated, one per page).
Some PDFs have 2 pages: read every page of a file and combine them into one JSON (a log often continues on page 2).

Rules:
- Read the images visually only. Do NOT run pdftotext or read the PDF text layer, do not open data/derived/b_text/, and do not open any JSON in data/derived/claude_extract/ or data/derived/claude_extract_opus2/ (only SCHEMA.md). (The text layer is used afterwards to check your reading, so it must stay independent.)
- The full page is large; to read small digits, crop and enlarge regions with Python PIL into `/tmp/claude-1016/s/209760107057/scratchpad/crops/r<group>/` and Read the crops. Work section by section: header block, layer columns (深度・層厚・土質・色調・記事), SPT columns (10cm毎の打撃回数, N値, 試験深度), groundwater. Put any helper script you write in that same `r<group>/` folder too (other groups run at the same time; never write to the scratchpad root). Keep the number of crops reasonable: do not re-read the same region many times.
- Follow the JSON schema in `/home/kai/boring-survey/data/derived/claude_extract/SCHEMA.md` exactly. Never guess: unreadable values are null and listed in "unreadable".
- Conventions (keep them the same across all files):
  - `spt[].depth_m` is the depth where the test starts (the upper end of the test interval). Put the full interval in `note` if it is written.
  - A test stopped at 50 blows: `n_value` 50, `penetration_cm` = actual penetration, the written form (e.g. 50/21) and any converted N printed on the sheet go in `note`.
  - Self-sinking (自沈): `n_value` 0, `blows_10cm` null, explain in `note`.
  - `groundwater_m` is a depth below ground (positive down). If the sheet gives an elevation or a value whose meaning is unclear, keep the text in `groundwater_text` and explain in `unreadable`. If several readings are given (different dates), write all of them with their dates in `groundwater_text` and set `groundwater_m` to the reading with the latest date.
  - If the page is not a borehole log at all (e.g. a cover page or a location map), still write a JSON with `layers: []`, `spt: []` and say what it is in `notes`.
- Write one JSON per PDF to `/home/kai/boring-survey/data/derived/claude_extract_opus2/<first 8 chars of file>.json` (UTF-8, ensure_ascii=False, indent 1). Validate it parses with python json.load.

Final report: at most 5 lines in total. One line per file: `<8 chars> layers=<n> spt=<n> conf=<header/layers/spt>` and, only if something important, a few words on it. No other text.
