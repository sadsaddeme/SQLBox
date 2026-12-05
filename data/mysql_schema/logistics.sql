-- logistics: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `warehouses` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `city` VARCHAR(255) NOT NULL,
  `capacity` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `shipments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `order_no` VARCHAR(255) NOT NULL,
  `warehouse_id` INT NOT NULL,
  `weight` DECIMAL(10,2) NOT NULL,
  `fee` INT NOT NULL,
  `shipped_at` DATETIME NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
