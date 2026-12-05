-- school: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）
SET NAMES utf8mb4;

CREATE TABLE `students` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(255) NOT NULL,
  `class` VARCHAR(255) NOT NULL,
  `gender` VARCHAR(255) NOT NULL,
  `age` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `courses` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(255) NOT NULL,
  `teacher` VARCHAR(255) NOT NULL,
  `credit` INT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `scores` (
  `student_id` INT NOT NULL AUTO_INCREMENT,
  `course_id` INT NOT NULL AUTO_INCREMENT,
  `score` INT NOT NULL,
  `exam_date` DATE NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
