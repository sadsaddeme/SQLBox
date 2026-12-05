-- hospital: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `clinics` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(255) NOT NULL,
  `floor` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `doctors` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(255) NOT NULL,
  `clinic_id` INT NOT NULL,
  `title` VARCHAR(255) NOT NULL,
  `fee` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `visits` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `patient` VARCHAR(255) NOT NULL,
  `doctor_id` INT NOT NULL,
  `fee` INT NOT NULL,
  `visit_date` DATE NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
