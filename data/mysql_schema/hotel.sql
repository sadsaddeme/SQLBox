-- hotel: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `stays` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `guest` VARCHAR(255) NOT NULL,
  `room_type` VARCHAR(255) NOT NULL,
  `check_in` DATE NOT NULL,
  `check_out` DATE NOT NULL,
  `price` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
