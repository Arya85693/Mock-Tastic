# Mock-Tastic

**CS3200 Introduction to Databases — group project proposal**

**Status: pending instructor approval.** Nothing in this repository is an approved design yet. Schema, features, and stack stay as proposed until the instructor signs off. Do not treat this README as a locked specification.

| | |
|---|---|
| Course | CS3200 Introduction to Databases |
| Members | Aryamaan Roy Choudhury, Rishab Madhugiri |
| Working title | Mock-Tastic |
| Proposal title | Portfolio — Cocktail and Mocktail Discovery and Recipe Management System |

The proposal uses three names: the title says **Portfolio**, the overview and expected outcome say **Mock-Tastic**, and the implementation section says **Pourfolio**. This repo uses **Mock-Tastic**. Confirm the official name with the instructor before building.

## What the app is

A web app for discovering, creating, organizing, and reviewing cocktail and mocktail recipes. It is meant to hold drinks, ingredients, preparation steps, ratings, and estimated costs in one place, including nonalcoholic drinks so the app is usable by people under the legal drinking age.

Users should be able to find drinks by preference, ingredients they already have, and budget, instead of jumping between recipe sites.

## Proposed stack

- **App:** Next.js and TypeScript
- **Database:** Supabase (PostgreSQL)
- **Data load:** a small Python ETL pipeline using Pandas

## Proposed database

Tables named in the proposal:

- Users
- Drinks
- Ingredients
- Recipes
- Reviews
- Favorites
- UserInventory

Relationships called out in the proposal:

- Primary and foreign keys throughout
- Many-to-many between drinks and ingredients
- Many-to-many between users and favorite drinks

The goal is less duplicated data and consistent records. Exact columns, keys, and extra tables (for example a drink–ingredient junction table) are not specified yet and should be designed after approval.

## Proposed features

- Browse drinks and view preparation instructions
- Filter by category, ingredients, flavor profile, and difficulty
- Registered users can create and edit their own recipes
- Save favorites
- Submit ratings and reviews
- Manage a personal ingredient inventory
- Ingredient-based search: drinks that can be made from ingredients the user already has
- Estimated preparation cost so recipes can be compared
- Nonalcoholic alternatives to traditional cocktails

## Database work the course expects us to show

- All four CRUD operations on recipes, reviews, and inventory records
- SQL that uses joins, aggregations, and subqueries for:
  - ingredient-based search
  - estimated preparation cost
  - recipe comparison
  - user ratings
- A Python ETL pipeline that:
  - pulls cocktail and mocktail recipes from public datasets
  - cleans and standardizes ingredient names and measurements
  - loads the result into PostgreSQL

## What we still have to do

This is the work implied by the proposal. Order and scope can change after the instructor reviews it.

1. **Get the proposal approved.** Wait for feedback before locking the schema or writing the app.
2. **Settle the project name** (Mock-Tastic, Portfolio, or Pourfolio).
3. **Design the relational schema** in more detail than the proposal: columns, primary keys, foreign keys, junction tables for the many-to-many relationships, and constraints.
4. **Pick public recipe data** and define how the ETL will clean names and measurements.
5. **Stand up PostgreSQL on Supabase** and load the cleaned data.
6. **Build the Next.js app** for browse, filter, recipe detail, accounts, favorites, reviews, inventory, “what can I make,” and cost.
7. **Write the SQL** (joins, aggregations, subqueries) behind search, cost, comparison, and ratings, and support create, read, update, and delete for recipes, reviews, and inventory.

## Repository right now

This repository only holds the proposal summary. There is no application code, schema, or ETL script yet.
