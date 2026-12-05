-- loan: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `loans` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `customer` VARCHAR(255) NOT NULL,
  `amount` INT NOT NULL,
  `due_date` DATE NOT NULL,
  `repay_date` DATE,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
