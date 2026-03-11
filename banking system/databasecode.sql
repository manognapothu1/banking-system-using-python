create database meghana;
use meghana;

DELIMITER //
CREATE PROCEDURE getData()
BEGIN
    SELECT * FROM course;
END //
DELIMITER ;

CALL getData();