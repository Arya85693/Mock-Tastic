TA feedback on the Moctastic drink-recipe database project: add more complex queries (triggers, transactions) and expand data sources beyond the CocktailDB API.
Moctastic Project Overview
Moctastic is a website with a front end and a MySQL back end storing alcoholic and non-alcoholic drink recipes, names and ingredients.
Users can like, save and contribute recipes, and keep favorites in their own user profile.
Data comes from the CocktailDB API through a Python ETL pipeline that extracts, cleans and stores it in the database.
Planned queries: recipes matching selected ingredients, recipes missing only one or two ingredients, and recipes within a user's cost limit.
Age handling: recipes split into alcoholic and non-alcoholic via a drop-down, relying on user truth; TA doesn't expect the professor to be harsh on this.

TA Feedback
Use more complex queries, such as triggers from this past week and transactions covered in the next class; the professor is looking for these.
Main challenge is connecting the database to the user interface: flesh out the UI and make sure data is compatible.
Expand data sources beyond the single CocktailDB API, for example a separate source for reviews; multiple sources make complex queries more useful.
For cost estimates, store ingredient pricing in the database and pull from it.
