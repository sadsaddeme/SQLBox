-- bank: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `accounts` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `customer` VARCHAR(255) NOT NULL,
  `city` VARCHAR(255) NOT NULL,
  `type` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `transactions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `account_id` INT NOT NULL,
  `amount` INT NOT NULL,
  `kind` VARCHAR(255) NOT NULL,
  `created_at` DATETIME NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
