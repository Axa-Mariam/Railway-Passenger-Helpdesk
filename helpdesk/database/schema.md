# Railway Timetable SQLite Schema

Database file: `helpdesk/database/rail timetable.db` (opened read-only via `?mode=ro`).

## Query Rules
- Only read-only `SELECT` (or `WITH ... SELECT`) queries are allowed.
- Write, DDL, or administrative statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `ATTACH`, `PRAGMA`, etc.) are blocked.
- Inspect actual table and column names dynamically via `PRAGMA table_info(...)` / `