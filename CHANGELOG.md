# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `shiftpulse demo <folder>`: write the example files and print the commands to
  try them, so `pip` users can test without cloning the repository.
- Spanish (`--lang es`) for the scorecard, the alerts and the chat message.

### Fixed

- `shiftpulse merge` no longer drops columns that only appear in later
  exports. The output now has the union of all columns, in order of first
  appearance, and earlier rows get an empty value for them.

## [0.1.0] - 2026-12-02

### Added

- `shiftpulse scorecard`: hourly scorecard per shift with attainment,
  end-of-shift projection, UPH, green/yellow/red status, alerts and a message
  for the team chat, in English and Brazilian Portuguese. Text, message and
  JSON output.
- Configurable shifts (`--shifts`), with night shifts counted on the day they
  start.
- `shiftpulse merge`: merge repeated CSV/ZIP exports keeping the newest row per
  key.
- `shiftpulse clean`: standardize text in CSV and Excel files.
- `shiftpulse combine`: stack many CSV/Excel files into one with a source column.
- Column names recognized in English and Portuguese; `,`, `;` and tab
  delimiters; Brazilian and English number formats.
