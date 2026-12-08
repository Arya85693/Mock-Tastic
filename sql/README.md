# sql/: the MySQL scripts

The MySQL scripts that build and fill the `mocktastic` database. The full requirements are in `docs/planning/MYSQL-SPEC.md`.

Run them in this order in MySQL Workbench (File → Open SQL Script, then the lightning-bolt button):

| # | File | What it creates | Handed in |
|---|---|---|---|
| 1 | `01_schema.sql` | Drops and recreates the `mocktastic` database and all 13 tables | in the backup |
| 2 | `02_functions.sql` | Stored functions (`drink_cost`, `drink_sugar`) | in the backup |
| 3 | `03_views.sql` | Views (`CurrentIngredientPrice`, `DrinkCost`, `DrinkNutrition`) | in the backup |
| 4 | `04_triggers.sql` | Triggers (rating sync, no self-review, price history, deleted-recipe log, rating fix when a user is deleted) | in the backup |
| 5 | `05_procedures.sql` | Stored procedures (`make_drink`, `merge_ingredients`, `add_review`) | in the backup |
| 6 | `06_load_data.sql` | Loads `etl/data/csv_for_mysql/01_…` to `11_…` in number order (or use Workbench's Table Data Import Wizard instead) | in the backup (as data) |
| 7 | `07_tests.sql` | Checks that constraints and triggers work, plus a rollback demo. Your live demo script | no |
| 8 | `project_group38_queries.sql` | The graded queries, each with an English comment above it | **yes** |
| 9 | `project_group38_backup.sql` | Full backup (Workbench Data Export): every table, view, trigger, function, procedure and all the data. Running it on its own rebuilds the whole database | **yes** |

To refresh the backup after changing the data, export it again with **Server → Data Export** (tick stored procedures/functions and triggers, choose "Export to Self-Contained File", tick "Include Create Schema").
