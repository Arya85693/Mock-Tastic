-- Creates the database and all 13 tables. Prerequisite: MySQL 8.0.16+.
-- WARNING: This script deletes the existing mocktastic database and all its data.
DROP DATABASE IF EXISTS mocktastic;
CREATE DATABASE mocktastic CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE mocktastic;

CREATE TABLE Sources (
  source_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  source_type ENUM('api','website','csv','manual','synthetic','user') NOT NULL,
  url VARCHAR(500) NULL,
  retrieved_at DATETIME NULL
) ENGINE=InnoDB;

CREATE TABLE Users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(45) NOT NULL UNIQUE,
  email VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  date_created DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  source_id INT NULL,
  CONSTRAINT fk_users_source FOREIGN KEY (source_id) REFERENCES Sources(source_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE Ingredients (
  ingredient_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL UNIQUE,
  ingredient_type VARCHAR(50) NULL,
  is_alcoholic BOOLEAN NOT NULL DEFAULT FALSE,
  base_unit ENUM('ml','g','each') NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IngredientAliases (
  alias VARCHAR(150) PRIMARY KEY,
  ingredient_id INT NOT NULL,
  CONSTRAINT fk_alias_ingredient FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Drinks (
  drink_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL UNIQUE,
  category VARCHAR(100) NOT NULL,
  flavor_profile ENUM('Sour','Sweet','Bitter','Creamy','Fruity','Herbal','Spicy', 'Strong','Refreshing','Balanced','Other') NOT NULL,
  make_difficulty ENUM('Easy','Medium','Hard') NOT NULL,
  is_alcoholic BOOLEAN NOT NULL DEFAULT FALSE,
  glass VARCHAR(100) NULL,
  instructions TEXT NOT NULL,
  source_id INT NOT NULL,
  created_by INT NULL,
  date_added DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  avg_rating DECIMAL(3,2) NOT NULL DEFAULT 0,
  review_count INT NOT NULL DEFAULT 0,
  CONSTRAINT chk_drink_avg CHECK (avg_rating BETWEEN 0 AND 5),
  CONSTRAINT chk_drink_reviews CHECK (review_count >= 0),
  CONSTRAINT fk_drink_source FOREIGN KEY (source_id) REFERENCES Sources(source_id) ON DELETE RESTRICT,
  CONSTRAINT fk_drink_creator FOREIGN KEY (created_by) REFERENCES Users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE Recipes (
  drink_id INT NOT NULL,
  ingredient_id INT NOT NULL,
  quantity DECIMAL(12,3) NULL,
  display_measure VARCHAR(100) NULL,
  is_optional BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (drink_id, ingredient_id),
  CONSTRAINT chk_recipe_quantity CHECK (quantity IS NULL OR quantity > 0),
  CONSTRAINT fk_recipe_drink FOREIGN KEY (drink_id) REFERENCES Drinks(drink_id) ON DELETE CASCADE,
  CONSTRAINT fk_recipe_ingredient FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IngredientNutrition (
  ingredient_id INT PRIMARY KEY,
  product_barcode VARCHAR(50) NULL,
  product_name VARCHAR(255) NULL,
  kcal_per_100 DECIMAL(12,3) NULL,
  sugar_g_per_100 DECIMAL(12,3) NULL,
  carbs_g_per_100 DECIMAL(12,3) NULL,
  source_id INT NULL,
  retrieved_at DATETIME NULL,
  CONSTRAINT chk_nutrition_kcal CHECK (kcal_per_100 IS NULL OR kcal_per_100 >= 0),
  CONSTRAINT chk_nutrition_sugar CHECK (sugar_g_per_100 IS NULL OR sugar_g_per_100 >= 0),
  CONSTRAINT chk_nutrition_carbs CHECK (carbs_g_per_100 IS NULL OR carbs_g_per_100 >= 0),
  CONSTRAINT fk_nutrition_ingredient FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE,
  CONSTRAINT fk_nutrition_source FOREIGN KEY (source_id) REFERENCES Sources(source_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IngredientPrices (
  price_id INT AUTO_INCREMENT PRIMARY KEY,
  ingredient_id INT NOT NULL,
  source_id INT NOT NULL,
  store_name VARCHAR(150) NULL,
  package_price DECIMAL(10,2) NOT NULL,
  package_amount DECIMAL(12,3) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'USD',
  price_per_unit DECIMAL(16,6) GENERATED ALWAYS AS (package_price / package_amount) STORED,
  recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_price_positive CHECK (package_price > 0),
  CONSTRAINT chk_package_positive CHECK (package_amount > 0),
  CONSTRAINT chk_price_currency CHECK (currency REGEXP '^[A-Z]{3}$'),
  CONSTRAINT fk_price_ingredient FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE,
  CONSTRAINT fk_price_source FOREIGN KEY (source_id) REFERENCES Sources(source_id) ON DELETE RESTRICT,
  INDEX idx_prices_current (ingredient_id, recorded_at DESC, price_id DESC)
) ENGINE=InnoDB;

-- Historical price_id is deliberately NOT a foreign key: preserve audit rows if prices are removed.
CREATE TABLE PriceHistory (
  history_id INT AUTO_INCREMENT PRIMARY KEY,
  price_id INT NOT NULL,
  old_price DECIMAL(10,2) NOT NULL,
  new_price DECIMAL(10,2) NOT NULL,
  changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_pricehistory_price (price_id, changed_at)
) ENGINE=InnoDB;

CREATE TABLE Reviews (
  review_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  drink_id INT NOT NULL,
  rating TINYINT NOT NULL,
  comment VARCHAR(500) NULL,
  source_id INT NULL,
  date_created DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_review_rating CHECK (rating BETWEEN 1 AND 5),
  CONSTRAINT uq_user_drink_review UNIQUE (user_id, drink_id),
  CONSTRAINT fk_review_user FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_review_drink FOREIGN KEY (drink_id) REFERENCES Drinks(drink_id) ON DELETE CASCADE,
  CONSTRAINT fk_review_source FOREIGN KEY (source_id) REFERENCES Sources(source_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE Favorites (
  user_id INT NOT NULL,
  drink_id INT NOT NULL,
  date_saved DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, drink_id),
  CONSTRAINT fk_favorite_user FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_favorite_drink FOREIGN KEY (drink_id) REFERENCES Drinks(drink_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE UserInventory (
  user_id INT NOT NULL,
  ingredient_id INT NOT NULL,
  quantity DECIMAL(12,3) NOT NULL DEFAULT 0,
  updated_at DATETIME NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, ingredient_id),
  CONSTRAINT chk_inventory_nonnegative CHECK (quantity >= 0),
  CONSTRAINT fk_inventory_user FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_inventory_ingredient FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE DeletedDrinksLog (
  log_id INT AUTO_INCREMENT PRIMARY KEY,
  drink_id INT NOT NULL,
  name VARCHAR(150) NOT NULL,
  created_by INT NULL,
  deleted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
