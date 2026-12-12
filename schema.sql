DROP DATABASE IF EXISTS student_skill_exchange;

CREATE DATABASE student_skill_exchange;

USE student_skill_exchange;


-- =====================================================
-- STUDENTS
-- =====================================================

CREATE TABLE students (
    id INT AUTO_INCREMENT PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    email VARCHAR(150) NOT NULL UNIQUE,

    mobile VARCHAR(20) NOT NULL,

    college VARCHAR(150),

    course VARCHAR(100),

    semester VARCHAR(30),

    password_hash VARCHAR(255) NOT NULL,

    bio TEXT,

    is_blocked BOOLEAN DEFAULT FALSE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- ADMINS
-- =====================================================

CREATE TABLE admins (
    id INT AUTO_INCREMENT PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    email VARCHAR(150) NOT NULL UNIQUE,

    password_hash VARCHAR(255) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- CATEGORIES
-- =====================================================

CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,

    name VARCHAR(100) NOT NULL UNIQUE,

    description TEXT
);


-- =====================================================
-- SKILLS
-- =====================================================

CREATE TABLE skills (
    id INT AUTO_INCREMENT PRIMARY KEY,

    category_id INT,

    name VARCHAR(100) NOT NULL UNIQUE,

    description TEXT,

    FOREIGN KEY (category_id)
        REFERENCES categories(id)
        ON DELETE SET NULL
);


-- =====================================================
-- STUDENT SKILLS
-- =====================================================

CREATE TABLE student_skills (
    id INT AUTO_INCREMENT PRIMARY KEY,

    student_id INT NOT NULL,

    skill_id INT NOT NULL,

    skill_type ENUM('teach', 'learn') NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(student_id, skill_id, skill_type),

    FOREIGN KEY (student_id)
        REFERENCES students(id)
        ON DELETE CASCADE,

    FOREIGN KEY (skill_id)
        REFERENCES skills(id)
        ON DELETE CASCADE
);


-- =====================================================
-- EXCHANGE REQUESTS
-- =====================================================

CREATE TABLE exchange_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,

    sender_id INT NOT NULL,

    receiver_id INT NOT NULL,

    teach_skill_id INT NOT NULL,

    learn_skill_id INT NOT NULL,

    message TEXT,

    status ENUM(
        'pending',
        'accepted',
        'rejected',
        'completed'
    ) DEFAULT 'pending',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (sender_id)
        REFERENCES students(id)
        ON DELETE CASCADE,

    FOREIGN KEY (receiver_id)
        REFERENCES students(id)
        ON DELETE CASCADE,

    FOREIGN KEY (teach_skill_id)
        REFERENCES skills(id),

    FOREIGN KEY (learn_skill_id)
        REFERENCES skills(id)
);


-- =====================================================
-- REVIEWS
-- =====================================================

CREATE TABLE reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,

    request_id INT NOT NULL,

    reviewer_id INT NOT NULL,

    reviewee_id INT NOT NULL,

    rating INT NOT NULL,

    review_text TEXT,

    is_reported BOOLEAN DEFAULT FALSE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(request_id, reviewer_id),

    FOREIGN KEY (request_id)
        REFERENCES exchange_requests(id)
        ON DELETE CASCADE,

    FOREIGN KEY (reviewer_id)
        REFERENCES students(id)
        ON DELETE CASCADE,

    FOREIGN KEY (reviewee_id)
        REFERENCES students(id)
        ON DELETE CASCADE
);


-- =====================================================
-- CATEGORIES DATA
-- =====================================================

INSERT INTO categories
(name, description)
VALUES
('Programming', 'Programming and software development skills'),

('Designing', 'Graphic and UI design skills'),

('Marketing', 'Digital and traditional marketing skills'),

('Communication', 'Communication and language skills'),

('Video Editing', 'Video editing and production skills');


-- =====================================================
-- SKILLS DATA
-- =====================================================

INSERT INTO skills
(category_id, name, description)
VALUES

(1, 'Python', 'Python programming'),

(1, 'HTML', 'Web development with HTML'),

(1, 'CSS', 'Website styling with CSS'),

(1, 'Java', 'Java programming'),

(1, 'JavaScript', 'Web programming'),

(1, 'AI/ML', 'Artificial Intelligence and Machine Learning'),

(2, 'Photoshop', 'Image editing and graphic design'),

(2, 'UI Design', 'User interface design'),

(2, 'Graphic Design', 'Graphic designing'),

(3, 'Digital Marketing', 'Online marketing'),

(3, 'SEO', 'Search Engine Optimization'),

(4, 'English Communication', 'English communication'),

(4, 'Public Speaking', 'Public speaking'),

(5, 'Video Editing', 'Video editing'),

(5, 'Premiere Pro', 'Adobe Premiere Pro');


DESCRIBE students;


ALTER TABLE students
ADD COLUMN profile_photo VARCHAR(255) NULL;

DESCRIBE exchange_requests;

CREATE TABLE messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender_id INT NOT NULL,
    receiver_id INT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender_id INT NOT NULL,
    receiver_id INT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE scheduled_classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    exchange_request_id INT NOT NULL,
    organizer_id INT NOT NULL,
    invited_student_id INT NOT NULL,
    skill_id INT NOT NULL,
    class_title VARCHAR(150) NOT NULL,
    class_date DATE NOT NULL,
    class_time TIME NOT NULL,
    meeting_platform VARCHAR(30) NOT NULL,
    meeting_link VARCHAR(500) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
