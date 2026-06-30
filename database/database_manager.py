# მოდულების იმპორტი
import os
import sqlite3
from models.room import (
    ADMINISTRATIVE_ROOM_TYPE,
    COMPUTER_LAB_ROOM_TYPE,
    LECTURE_HALL_ROOM_TYPE,
    LECTURE_ROOM_TYPES,
    ROOM_TYPES,
)
from security.passwords import hash_password

ROOM_TYPE_SQL_LIST = ", ".join(f"'{room_type}'" for room_type in ROOM_TYPES)
LECTURE_ROOM_TYPE_SQL_LIST = ", ".join(
    f"'{room_type}'" for room_type in LECTURE_ROOM_TYPES
)
TIMETABLE_DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
)
TIMETABLE_DAY_SQL_LIST = ", ".join(f"'{day}'" for day in TIMETABLE_DAYS)
TIMETABLE_LECTURE_BLOCKS = (
    ("09:00", "10:50"),
    ("10:00", "11:50"),
    ("11:00", "12:50"),
    ("12:00", "13:50"),
    ("13:00", "14:50"),
    ("14:00", "15:50"),
    ("15:00", "16:50"),
    ("16:00", "17:50"),
    ("17:00", "18:50"),
    ("18:00", "19:50"),
    ("19:00", "20:50"),
)
TIMETABLE_LECTURE_BLOCK_SQL_CONDITION = " OR ".join(
    f"(NEW.start_time = '{start_time}' AND NEW.end_time = '{end_time}')"
    for start_time, end_time in TIMETABLE_LECTURE_BLOCKS
)

# კლასი ბაზებთან სამუშაოდ
class DatabaseManager:
    # კლასის ცვლადები, რომლებსაც მოგვიანებით ვიყენებთ
    # სახელი სიმარტივისთვის
    DB_NAME = "system_database.db"
    # როლების შესამოწმებლად
    ALLOWED_ROLES = (
        "Admin",
        "Scheduler Manager",
        "Teacher",
        "Student",
        "Viewer",
    )
    # მინიმუმ ორი შენობის ქონისთვის
    # საწყის მონაცემებში Building A და Building B გამოიყენება
    DEFAULT_BUILDINGS = ("Building A", "Building B")
    DEFAULT_ADMIN_ROOM_CAPACITY = 10
    DEFAULT_LAB_CAPACITY = 30
    DEFAULT_LECTURE_HALL_CAPACITY = 60
    DEFAULT_PYTHON_GROUP_CAPACITY = 30
    DEFAULT_CALCULUS_GROUP_CAPACITY = 50
    DEFAULT_DATA_SEED_KEY = "default_university_data"
    DEFAULT_SUBJECT_GROUP_CODES = tuple(
        f"{course}.{group}"
        for course in range(1, 4)
        for group in range(1, 4)
    )

    # კლასის კონსტრუქტორი, თუ კლასის შექმნის დროს სახელს დავუწერთ შექმნის ახალ ბაზას ტესტირებისთვის, რათა მთავარი ბაზა არ ავურიოთ
    def __init__(self, db_name=None):
        # დირექტორიების პოვნა
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # იმისთვის, რომ ბაზა შეინახოს მთავარ პროექტის ფოლდერში და არა დატაბეიზ ფოლდერში
        project_root = os.path.dirname(current_dir)

        # თუ სახელი არ მივუთითეთ იმუშავებს მთავარ ბაზაზე
        if db_name is None:
            db_name = self.DB_NAME

        # იმისთვის, რომ მნიშვნელობა არ ქონდეს ბაზა საიდან გაიხსნება
        if not os.path.isabs(db_name):
            db_name = os.path.join(project_root, db_name)

        self.db_name = db_name
        # იმისთვის, რომ გაშვებისას ავტომატურად შექმნას ცხრილები
        self.create_tables()

    # მეთოდი ბაზასთან კავშირისთვის
    def connect(self):
        conn = sqlite3.connect(self.db_name)
        # იმისთვის, რომ აპლიკაციამ არასწორი მონაცემები არ შეინახოს და გამოიყენოს, მაგალითად უკვე წაშლილი მონაცემები
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # მეთოდი ცხრილების შესაქმნელად
    def create_tables(self):
        conn = self.connect()
        cursor = conn.cursor()

        #1.users ცხრილი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                role VARCHAR(50) NOT NULL
                    CHECK (role IN (
                        'Admin', 'Scheduler Manager', 'Teacher', 'Student', 'Viewer'
                    ))
            )
        """)

        #2.teachers ცხრილი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name VARCHAR(50) NOT NULL,
                email VARCHAR(50),
                phone VARCHAR(50)
            )
        """)

        #3.buildings ცხრილი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS buildings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(50) UNIQUE NOT NULL
            )
        """)

        #4.rooms ცხრილი
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_number VARCHAR(50) NOT NULL,
                building_id INTEGER NOT NULL,
                capacity INTEGER NOT NULL,
                room_type VARCHAR(50) NOT NULL DEFAULT '{LECTURE_HALL_ROOM_TYPE}'
                    CHECK (room_type IN ({ROOM_TYPE_SQL_LIST})),
                UNIQUE (building_id, room_number),
                FOREIGN KEY (building_id) REFERENCES buildings(id)
            )
        """)

        #5.subjects ცხრილი
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(50) NOT NULL COLLATE NOCASE UNIQUE,
                hours_per_week INTEGER NOT NULL,
                required_room_type VARCHAR(50) NOT NULL DEFAULT '{LECTURE_HALL_ROOM_TYPE}'
                    CHECK (required_room_type IN ({LECTURE_ROOM_TYPE_SQL_LIST}))
            )
        """)

        #6. საგნის სასწავლო ჯგუფები
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subject_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                group_code VARCHAR(50) NOT NULL,
                teacher_id INTEGER,
                is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
                max_students INTEGER NOT NULL CHECK (max_students > 0),
                UNIQUE (subject_id, group_code),
                FOREIGN KEY (subject_id) REFERENCES subjects(id),
                FOREIGN KEY (teacher_id) REFERENCES teachers(id)
            )
        """)

        #7.განრიგის ცხრილი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_group_id INTEGER NOT NULL,
                room_id INTEGER NOT NULL,
                day VARCHAR(50) NOT NULL,
                start_time VARCHAR(50) NOT NULL,
                end_time VARCHAR(50) NOT NULL,
                is_locked INTEGER NOT NULL DEFAULT 0 CHECK (is_locked IN (0, 1)),
                FOREIGN KEY (subject_group_id) REFERENCES subject_groups(id),
                FOREIGN KEY (room_id) REFERENCES rooms(id)
            )
        """)

        #8. მასწავლებლის ხელმისაწვდომობის ცხრილი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS teacher_availability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                teacher_id INTEGER NOT NULL,
                day VARCHAR(50) NOT NULL,
                start_time VARCHAR(50) NOT NULL,
                end_time VARCHAR(50) NOT NULL,
                UNIQUE (teacher_id, day, start_time, end_time),
                FOREIGN KEY (teacher_id) REFERENCES teachers(id)
            )
        """)

        #9. მომხმარებლის ანგარიშისა და მასწავლებლის პროფილის კავშირი
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS teacher_accounts (
                user_id INTEGER PRIMARY KEY,
                teacher_id INTEGER UNIQUE NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (teacher_id) REFERENCES teachers(id)
            )
        """)

        #10. სტუდენტი სხვადასხვა საგნის სასწავლო ჯგუფებში დამოუკიდებლად ირიცხება
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS student_subject_group_enrollments (
                user_id INTEGER NOT NULL,
                subject_group_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, subject_group_id),
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (subject_group_id) REFERENCES subject_groups(id)
            )
        """)

        #11. სტუდენტის პირადი მონაცემები მომხმარებლის ანგარიშს უკავშირდება
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS student_profiles (
                user_id INTEGER PRIMARY KEY,
                full_name VARCHAR(100) NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                phone VARCHAR(50),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        #12. ადმინისტრატორის დასადასტურებელი საჯარო რეგისტრაციის მოთხოვნები
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pending_registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                requested_role VARCHAR(50) NOT NULL
                    CHECK (requested_role IN (
                        'Scheduler Manager', 'Teacher', 'Student'
                    )),
                teacher_id INTEGER UNIQUE,
                full_name VARCHAR(100),
                email VARCHAR(100) UNIQUE,
                phone VARCHAR(50),
                requested_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (teacher_id) REFERENCES teachers(id)
            )
        """)

        #13. საგნის შეფასების კომპონენტები და მათი მაქსიმალური ქულები
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subject_score_components (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                name VARCHAR(100) NOT NULL,
                component_order INTEGER NOT NULL
                    CHECK (component_order > 0),
                max_score REAL NOT NULL
                    CHECK (
                        max_score > 0
                        AND max_score <= 100
                        AND max_score = ROUND(max_score, 1)
                    ),
                UNIQUE (subject_id, name),
                UNIQUE (subject_id, component_order),
                FOREIGN KEY (subject_id) REFERENCES subjects(id)
            )
        """)

        #14. სტუდენტის ქულა შეფასების თითოეული კომპონენტისთვის
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS student_scores (
                user_id INTEGER NOT NULL,
                score_component_id INTEGER NOT NULL,
                score REAL NOT NULL
                    CHECK (score >= 0 AND score = ROUND(score, 1)),
                graded_by_teacher_id INTEGER NOT NULL,
                updated_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, score_component_id),
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (score_component_id) REFERENCES subject_score_components(id),
                FOREIGN KEY (graded_by_teacher_id) REFERENCES teachers(id)
            )
        """)

        #15. გამოქვეყნებული საბოლოო ქულები სტუდენტის საგნის ჯგუფისთვის
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS final_grade_publications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_user_id INTEGER NOT NULL,
                subject_group_id INTEGER NOT NULL,
                final_score REAL NOT NULL
                    CHECK (
                        final_score >= 0
                        AND final_score <= 100
                        AND final_score = ROUND(final_score, 1)
                    ),
                published_by_teacher_id INTEGER NOT NULL,
                published_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (student_user_id, subject_group_id),
                FOREIGN KEY (student_user_id) REFERENCES users(id),
                FOREIGN KEY (subject_group_id) REFERENCES subject_groups(id),
                FOREIGN KEY (published_by_teacher_id) REFERENCES teachers(id)
            )
        """)

        #16. უჩვეულო ქულის ცვლილებები ადმინისტრატორის ხელით გადასამოწმებლად
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS score_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_user_id INTEGER NOT NULL,
                score_component_id INTEGER NOT NULL,
                previous_average_percent REAL NOT NULL,
                new_score_percent REAL NOT NULL,
                improvement_percent REAL NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Pending', 'Reviewed', 'Dismissed')),
                created_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed_at VARCHAR(50),
                reviewed_by_user_id INTEGER,
                UNIQUE (student_user_id, score_component_id),
                FOREIGN KEY (student_user_id, score_component_id)
                    REFERENCES student_scores(user_id, score_component_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (reviewed_by_user_id) REFERENCES users(id)
            )
        """)

        #17. აპლიკაციის შიდა შეტყობინებები თითოეულ მიმღებზე ცალკე ინახება
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_user_id INTEGER NOT NULL,
                recipient_user_id INTEGER NOT NULL,
                title VARCHAR(150) NOT NULL
                    CHECK (TRIM(title) != '' AND LENGTH(title) <= 150),
                message TEXT NOT NULL CHECK (TRIM(message) != ''),
                is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
                created_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                read_at VARCHAR(50),
                CHECK (sender_user_id != recipient_user_id),
                FOREIGN KEY (sender_user_id) REFERENCES users(id),
                FOREIGN KEY (recipient_user_id) REFERENCES users(id)
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_notifications_recipient
            ON notifications (recipient_user_id, is_read, created_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_notifications_sender
            ON notifications (sender_user_id, created_at)
        """)
        self.create_notification_guards(cursor)

        # ბოლო შენახული განრიგის მიმღებებს ინახავს, რომ რეგენერაციისას ძველი მონაწილეებიც შეტყობინდნენ
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS timetable_notification_recipients (
                user_id INTEGER PRIMARY KEY,
                captured_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        self.seed_timetable_notification_recipients(cursor)

        # საწყისი მონაცემების ერთხელ ჩასმის სტატუსს ინახავს
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS seed_history (
                seed_key VARCHAR(100) PRIMARY KEY,
                seeded_at VARCHAR(50) NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # სტუდენტის ჩარიცხვების ტევადობასა და თითო საგანში ერთ ჯგუფს იცავს
        self.create_student_enrollment_guards(cursor)

        # შეფასების კომპონენტებისა და სტუდენტის ქულების სისწორეს იცავს
        self.create_score_guards(cursor)
        self.create_teacher_cluster_guards(cursor)
        self.create_teacher_availability_guards(cursor)

        # ქმნის განრიგის კონფლიქტების დამცავ ინდექსებსა და ტრიგერებს
        self.create_timetable_conflict_guards(cursor)

        # საწყისი მონაცემების ჩასმა
        self.insert_default_data_once(cursor)
        self.insert_default_admin(cursor)

        # ცვლილებების შენახვა და ბაზასთან კავშირის დახურვა
        conn.commit()
        conn.close()

    # შეტყობინების სათაურსა და ტექსტს ბაზის დონეზე ამოწმებს
    def create_notification_guards(self, cursor):
        cursor.execute("DROP TRIGGER IF EXISTS validate_notification_insert")
        cursor.execute("DROP TRIGGER IF EXISTS validate_notification_update")

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_notification_insert
            BEFORE INSERT ON notifications
            BEGIN
                SELECT CASE
                    WHEN TRIM(NEW.title) = ''
                    THEN RAISE(ABORT, 'Notification title is required')
                END;

                SELECT CASE
                    WHEN LENGTH(NEW.title) > 150
                    THEN RAISE(ABORT, 'Notification title cannot exceed 150 characters')
                END;

                SELECT CASE
                    WHEN TRIM(NEW.message) = ''
                    THEN RAISE(ABORT, 'Notification message is required')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_notification_update
            BEFORE UPDATE OF title, message ON notifications
            BEGIN
                SELECT CASE
                    WHEN TRIM(NEW.title) = ''
                    THEN RAISE(ABORT, 'Notification title is required')
                END;

                SELECT CASE
                    WHEN LENGTH(NEW.title) > 150
                    THEN RAISE(ABORT, 'Notification title cannot exceed 150 characters')
                END;

                SELECT CASE
                    WHEN TRIM(NEW.message) = ''
                    THEN RAISE(ABORT, 'Notification message is required')
                END;
            END
        """)

    # არსებულ განრიგზე მიბმულ მომხმარებლებს პირველადი სურათისთვის ინახავს
    def seed_timetable_notification_recipients(self, cursor):
        cursor.execute("""
            INSERT OR IGNORE INTO timetable_notification_recipients (user_id)
            SELECT user_id
            FROM (
                SELECT DISTINCT teacher_accounts.user_id AS user_id
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = subject_groups.teacher_id

                UNION

                SELECT DISTINCT student_subject_group_enrollments.user_id AS user_id
                FROM timetable
                JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id =
                     timetable.subject_group_id
            )
            WHERE user_id IS NOT NULL
        """)

    # საგნის კომპონენტების ჯამსა და სტუდენტის ქულების უფლებამოსილებას ამოწმებს
    def create_score_guards(self, cursor):
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_score_components_subject
            ON subject_score_components (subject_id, component_order, id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_score_alerts_status
            ON score_alerts (status, id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_final_grades_student_group
            ON final_grade_publications (student_user_id, subject_group_id)
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_score_component_insert
            BEFORE INSERT ON subject_score_components
            BEGIN
                SELECT CASE
                    WHEN COALESCE((
                        SELECT SUM(max_score)
                        FROM subject_score_components
                        WHERE subject_id = NEW.subject_id
                    ), 0) + NEW.max_score > 100
                    THEN RAISE(ABORT, 'Subject score components cannot exceed 100 points')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_score_component_update
            BEFORE UPDATE ON subject_score_components
            BEGIN
                SELECT CASE
                    WHEN COALESCE((
                        SELECT SUM(max_score)
                        FROM subject_score_components
                        WHERE subject_id = NEW.subject_id
                          AND id != OLD.id
                    ), 0) + NEW.max_score > 100
                    THEN RAISE(ABORT, 'Subject score components cannot exceed 100 points')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM student_scores
                        WHERE score_component_id = OLD.id
                          AND score > NEW.max_score
                    )
                    THEN RAISE(ABORT, 'Maximum score cannot be below an existing student score')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_student_score_insert
            BEFORE INSERT ON student_scores
            BEGIN
                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM users
                        WHERE id = NEW.user_id AND role = 'Student'
                    )
                    THEN RAISE(ABORT, 'Scores can only be assigned to student accounts')
                END;

                SELECT CASE
                    WHEN NEW.score > (
                        SELECT max_score
                        FROM subject_score_components
                        WHERE id = NEW.score_component_id
                    )
                    THEN RAISE(ABORT, 'Score exceeds the component maximum')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM student_subject_group_enrollments AS enrollment
                        JOIN subject_groups
                          ON subject_groups.id = enrollment.subject_group_id
                        JOIN subject_score_components
                          ON subject_score_components.subject_id = subject_groups.subject_id
                        WHERE enrollment.user_id = NEW.user_id
                          AND subject_score_components.id = NEW.score_component_id
                          AND subject_groups.teacher_id = NEW.graded_by_teacher_id
                    )
                    THEN RAISE(ABORT, 'Teacher cannot grade this student for this subject')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_student_score_update
            BEFORE UPDATE ON student_scores
            BEGIN
                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM users
                        WHERE id = NEW.user_id AND role = 'Student'
                    )
                    THEN RAISE(ABORT, 'Scores can only be assigned to student accounts')
                END;

                SELECT CASE
                    WHEN NEW.score > (
                        SELECT max_score
                        FROM subject_score_components
                        WHERE id = NEW.score_component_id
                    )
                    THEN RAISE(ABORT, 'Score exceeds the component maximum')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM student_subject_group_enrollments AS enrollment
                        JOIN subject_groups
                          ON subject_groups.id = enrollment.subject_group_id
                        JOIN subject_score_components
                          ON subject_score_components.subject_id = subject_groups.subject_id
                        WHERE enrollment.user_id = NEW.user_id
                          AND subject_score_components.id = NEW.score_component_id
                          AND subject_groups.teacher_id = NEW.graded_by_teacher_id
                    )
                    THEN RAISE(ABORT, 'Teacher cannot grade this student for this subject')
                END;
            END
        """)

    # სტუდენტი ერთ საგანში მხოლოდ ერთ ჯგუფს ირჩევს და ჯგუფის ტევადობას ვერ აჭარბებს
    def create_student_enrollment_guards(self, cursor):
        cursor.execute("DROP TRIGGER IF EXISTS validate_student_enrollment_insert")
        cursor.execute("DROP TRIGGER IF EXISTS validate_subject_group_capacity_update")
        cursor.execute("DROP TRIGGER IF EXISTS validate_subject_group_subject_update")
        cursor.execute("DROP TRIGGER IF EXISTS validate_subject_group_deactivation")

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_student_enrollment_insert
            BEFORE INSERT ON student_subject_group_enrollments
            BEGIN
                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM users
                        WHERE id = NEW.user_id AND role = 'Student'
                    )
                    THEN RAISE(ABORT, 'Only student accounts can enroll in subject groups')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND is_active = 1
                    )
                    THEN RAISE(
                        ABORT,
                        'Students cannot enroll in inactive subject groups'
                    )
                END;

                SELECT CASE
                    WHEN (
                        SELECT COUNT(*)
                        FROM student_subject_group_enrollments
                        WHERE subject_group_id = NEW.subject_group_id
                    ) >= (
                        SELECT max_students
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                    )
                    THEN RAISE(ABORT, 'Subject group has reached its student limit')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM student_subject_group_enrollments AS enrollment
                        JOIN subject_groups AS existing_group
                          ON existing_group.id = enrollment.subject_group_id
                        JOIN subject_groups AS selected_group
                          ON selected_group.id = NEW.subject_group_id
                        WHERE enrollment.user_id = NEW.user_id
                          AND existing_group.subject_id = selected_group.subject_id
                    )
                    THEN RAISE(ABORT, 'Student already belongs to a group for this subject')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable AS selected_lesson
                        JOIN student_subject_group_enrollments AS enrollment
                          ON enrollment.user_id = NEW.user_id
                        JOIN timetable AS existing_lesson
                          ON existing_lesson.subject_group_id = enrollment.subject_group_id
                        WHERE selected_lesson.subject_group_id = NEW.subject_group_id
                          AND selected_lesson.day = existing_lesson.day
                          AND selected_lesson.start_time < existing_lesson.end_time
                          AND existing_lesson.start_time < selected_lesson.end_time
                    )
                    THEN RAISE(ABORT, 'Subject group conflicts with the student timetable')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_subject_group_capacity_update
            BEFORE UPDATE OF max_students ON subject_groups
            BEGIN
                SELECT CASE
                    WHEN NEW.max_students < (
                        SELECT COUNT(*)
                        FROM student_subject_group_enrollments
                        WHERE subject_group_id = OLD.id
                    )
                    THEN RAISE(ABORT, 'Maximum students cannot be below current enrollment')
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_subject_group_subject_update
            BEFORE UPDATE OF subject_id ON subject_groups
            WHEN NEW.subject_id != OLD.subject_id
            BEGIN
                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM student_subject_group_enrollments
                        WHERE subject_group_id = OLD.id
                    )
                    THEN RAISE(
                        ABORT,
                        'Cannot change subject while students are enrolled in this group'
                    )
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_subject_group_deactivation
            BEFORE UPDATE OF is_active ON subject_groups
            WHEN OLD.is_active = 1 AND NEW.is_active = 0
            BEGIN
                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM student_subject_group_enrollments
                        WHERE subject_group_id = OLD.id
                    )
                    THEN RAISE(
                        ABORT,
                        'Cannot deactivate group while students are enrolled'
                    )
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        WHERE subject_group_id = OLD.id
                    )
                    THEN RAISE(
                        ABORT,
                        'Cannot deactivate group while timetable entries exist'
                    )
                END;
            END
        """)

    # ბაზის დონეზე იცავს განრიგს არასწორი და გადაფარული ჩანაწერებისგან
    # მასწავლებელი მხოლოდ ერთ საგანსა და ერთ ჯგუფურ კლასტერს ეკუთვნის
    def create_teacher_cluster_guards(self, cursor):
        cursor.execute("DROP TRIGGER IF EXISTS validate_teacher_cluster_insert")
        cursor.execute("DROP TRIGGER IF EXISTS validate_teacher_cluster_update")

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_teacher_cluster_insert
            BEFORE INSERT ON subject_groups
            WHEN NEW.teacher_id IS NOT NULL AND NEW.is_active = 1
            BEGIN
                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups AS existing_group
                        WHERE existing_group.teacher_id = NEW.teacher_id
                          AND existing_group.is_active = 1
                          AND (
                              existing_group.subject_id != NEW.subject_id
                              OR (
                                  CASE
                                      WHEN INSTR(existing_group.group_code, '.') > 0
                                      THEN SUBSTR(
                                          existing_group.group_code,
                                          1,
                                          INSTR(existing_group.group_code, '.') - 1
                                      )
                                      ELSE existing_group.group_code
                                  END
                              ) != (
                                  CASE
                                      WHEN INSTR(NEW.group_code, '.') > 0
                                      THEN SUBSTR(
                                          NEW.group_code,
                                          1,
                                          INSTR(NEW.group_code, '.') - 1
                                      )
                                      ELSE NEW.group_code
                                  END
                              )
                          )
                    )
                    THEN RAISE(
                        ABORT,
                        'Teacher can only be assigned to one subject group cluster'
                    )
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups AS existing_group
                        WHERE existing_group.subject_id = NEW.subject_id
                          AND existing_group.is_active = 1
                          AND existing_group.teacher_id IS NOT NULL
                          AND existing_group.teacher_id != NEW.teacher_id
                          AND (
                              CASE
                                  WHEN INSTR(existing_group.group_code, '.') > 0
                                  THEN SUBSTR(
                                      existing_group.group_code,
                                      1,
                                      INSTR(existing_group.group_code, '.') - 1
                                  )
                                  ELSE existing_group.group_code
                              END
                          ) = (
                              CASE
                                  WHEN INSTR(NEW.group_code, '.') > 0
                                  THEN SUBSTR(
                                      NEW.group_code,
                                      1,
                                      INSTR(NEW.group_code, '.') - 1
                                  )
                                  ELSE NEW.group_code
                              END
                          )
                    )
                    THEN RAISE(
                        ABORT,
                        'Subject group cluster must use one teacher'
                    )
                END;
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS validate_teacher_cluster_update
            BEFORE UPDATE OF subject_id, group_code, teacher_id, is_active ON subject_groups
            WHEN NEW.teacher_id IS NOT NULL AND NEW.is_active = 1
            BEGIN
                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups AS existing_group
                        WHERE existing_group.id != OLD.id
                          AND existing_group.teacher_id = NEW.teacher_id
                          AND existing_group.is_active = 1
                          AND (
                              existing_group.subject_id != NEW.subject_id
                              OR (
                                  CASE
                                      WHEN INSTR(existing_group.group_code, '.') > 0
                                      THEN SUBSTR(
                                          existing_group.group_code,
                                          1,
                                          INSTR(existing_group.group_code, '.') - 1
                                      )
                                      ELSE existing_group.group_code
                                  END
                              ) != (
                                  CASE
                                      WHEN INSTR(NEW.group_code, '.') > 0
                                      THEN SUBSTR(
                                          NEW.group_code,
                                          1,
                                          INSTR(NEW.group_code, '.') - 1
                                      )
                                      ELSE NEW.group_code
                                  END
                              )
                          )
                    )
                    THEN RAISE(
                        ABORT,
                        'Teacher can only be assigned to one subject group cluster'
                    )
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups AS existing_group
                        WHERE existing_group.id != OLD.id
                          AND existing_group.subject_id = NEW.subject_id
                          AND existing_group.is_active = 1
                          AND existing_group.teacher_id IS NOT NULL
                          AND existing_group.teacher_id != NEW.teacher_id
                          AND (
                              CASE
                                  WHEN INSTR(existing_group.group_code, '.') > 0
                                  THEN SUBSTR(
                                      existing_group.group_code,
                                      1,
                                      INSTR(existing_group.group_code, '.') - 1
                                  )
                                  ELSE existing_group.group_code
                              END
                          ) = (
                              CASE
                                  WHEN INSTR(NEW.group_code, '.') > 0
                                  THEN SUBSTR(
                                      NEW.group_code,
                                      1,
                                      INSTR(NEW.group_code, '.') - 1
                                  )
                                  ELSE NEW.group_code
                              END
                          )
                    )
                    THEN RAISE(
                        ABORT,
                        'Subject group cluster must use one teacher'
                    )
                END;
            END
        """)

    # მასწავლებლის მიუწვდომლობა არსებულ ლექციებს არ უნდა ეჯახებოდეს
    def create_teacher_availability_guards(self, cursor):
        cursor.execute("DROP TRIGGER IF EXISTS validate_teacher_availability_insert")
        cursor.execute("DROP TRIGGER IF EXISTS validate_teacher_availability_update")

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS validate_teacher_availability_insert
            BEFORE INSERT ON teacher_availability
            BEGIN
                SELECT CASE
                    WHEN NEW.day NOT IN ({TIMETABLE_DAY_SQL_LIST})
                    THEN RAISE(ABORT, 'Invalid teacher availability day')
                END;

                SELECT CASE
                    WHEN NOT ({TIMETABLE_LECTURE_BLOCK_SQL_CONDITION})
                    THEN RAISE(ABORT, 'Invalid teacher availability lecture block')
                END;

                SELECT CASE
                    WHEN NEW.start_time >= NEW.end_time
                    THEN RAISE(ABORT, 'Invalid teacher availability time range')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        JOIN subject_groups
                          ON subject_groups.id = timetable.subject_group_id
                        WHERE subject_groups.teacher_id = NEW.teacher_id
                          AND timetable.day = NEW.day
                          AND NEW.start_time < timetable.end_time
                          AND timetable.start_time < NEW.end_time
                    )
                    THEN RAISE(
                        ABORT,
                        'Teacher already has a lecture during this unavailable period'
                    )
                END;
            END
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS validate_teacher_availability_update
            BEFORE UPDATE OF teacher_id, day, start_time, end_time
            ON teacher_availability
            BEGIN
                SELECT CASE
                    WHEN NEW.day NOT IN ({TIMETABLE_DAY_SQL_LIST})
                    THEN RAISE(ABORT, 'Invalid teacher availability day')
                END;

                SELECT CASE
                    WHEN NOT ({TIMETABLE_LECTURE_BLOCK_SQL_CONDITION})
                    THEN RAISE(ABORT, 'Invalid teacher availability lecture block')
                END;

                SELECT CASE
                    WHEN NEW.start_time >= NEW.end_time
                    THEN RAISE(ABORT, 'Invalid teacher availability time range')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        JOIN subject_groups
                          ON subject_groups.id = timetable.subject_group_id
                        WHERE subject_groups.teacher_id = NEW.teacher_id
                          AND timetable.day = NEW.day
                          AND NEW.start_time < timetable.end_time
                          AND timetable.start_time < NEW.end_time
                    )
                    THEN RAISE(
                        ABORT,
                        'Teacher already has a lecture during this unavailable period'
                    )
                END;
            END
        """)

    def create_timetable_conflict_guards(self, cursor):
        cursor.execute("DROP TRIGGER IF EXISTS validate_timetable_insert")
        cursor.execute("DROP TRIGGER IF EXISTS validate_timetable_update")
        cursor.execute("DROP TRIGGER IF EXISTS validate_timetable_lock")
        cursor.execute("DROP TRIGGER IF EXISTS protect_locked_timetable_update")
        cursor.execute("DROP TRIGGER IF EXISTS protect_locked_timetable_delete")

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timetable_subject_group_time
            ON timetable (day, subject_group_id, start_time, end_time)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_subject_groups_teacher
            ON subject_groups (teacher_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_subject_groups_active
            ON subject_groups (is_active)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timetable_room_time
            ON timetable (day, room_id, start_time, end_time)
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS protect_locked_timetable_update
            BEFORE UPDATE OF subject_group_id, room_id, day, start_time, end_time
            ON timetable
            WHEN OLD.is_locked = 1
            BEGIN
                SELECT RAISE(ABORT, 'Locked timetable entry cannot be edited');
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS protect_locked_timetable_delete
            BEFORE DELETE ON timetable
            WHEN OLD.is_locked = 1
            BEGIN
                SELECT RAISE(ABORT, 'Locked timetable entry cannot be deleted');
            END
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS validate_timetable_insert
            BEFORE INSERT ON timetable
            BEGIN
                SELECT CASE
                    WHEN NEW.day NOT IN ({TIMETABLE_DAY_SQL_LIST})
                    THEN RAISE(ABORT, 'Invalid timetable day')
                END;

                SELECT CASE
                    WHEN NOT ({TIMETABLE_LECTURE_BLOCK_SQL_CONDITION})
                    THEN RAISE(ABORT, 'Invalid timetable lecture block')
                END;

                SELECT CASE
                    WHEN NEW.start_time >= NEW.end_time
                    THEN RAISE(ABORT, 'Invalid timetable time range')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND teacher_id IS NULL
                    )
                    THEN RAISE(ABORT, 'Subject group has no assigned teacher')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND is_active = 0
                    )
                    THEN RAISE(ABORT, 'Subject group is inactive')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM teacher_availability
                        JOIN subject_groups
                          ON subject_groups.teacher_id = teacher_availability.teacher_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND teacher_availability.day = NEW.day
                          AND NEW.start_time < teacher_availability.end_time
                          AND teacher_availability.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Teacher is unavailable for this timetable entry')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        JOIN rooms ON rooms.id = NEW.room_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND rooms.capacity >= subject_groups.max_students
                          AND rooms.room_type = subjects.required_room_type
                    )
                    THEN RAISE(ABORT, 'Invalid subject group or room assignment')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        WHERE subject_group_id = NEW.subject_group_id
                          AND day = NEW.day
                    )
                    THEN RAISE(ABORT, 'Subject group is already scheduled on this day')
                END;

                SELECT CASE
                    WHEN (
                        SELECT COUNT(*)
                        FROM timetable
                        WHERE subject_group_id = NEW.subject_group_id
                    ) >= (
                        SELECT subjects.hours_per_week / 2
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        WHERE subject_groups.id = NEW.subject_group_id
                    )
                    THEN RAISE(ABORT, 'Subject group weekly session limit reached')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable AS existing_timetable
                        JOIN subject_groups AS existing_group
                          ON existing_group.id = existing_timetable.subject_group_id
                        WHERE existing_timetable.day = NEW.day
                          AND (
                              existing_timetable.room_id = NEW.room_id
                              OR existing_timetable.subject_group_id = NEW.subject_group_id
                              OR existing_group.teacher_id = (
                                  SELECT teacher_id
                                  FROM subject_groups
                                  WHERE id = NEW.subject_group_id
                              )
                              OR EXISTS (
                                  SELECT 1
                                  FROM student_subject_group_enrollments AS candidate_students
                                  JOIN student_subject_group_enrollments AS existing_students
                                    ON existing_students.user_id = candidate_students.user_id
                                  WHERE candidate_students.subject_group_id = NEW.subject_group_id
                                    AND existing_students.subject_group_id = existing_timetable.subject_group_id
                              )
                          )
                          AND NEW.start_time < existing_timetable.end_time
                          AND existing_timetable.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Timetable overlap conflict')
                END;
            END
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS validate_timetable_update
            BEFORE UPDATE OF subject_group_id, room_id, day, start_time, end_time
            ON timetable
            BEGIN
                SELECT CASE
                    WHEN NEW.day NOT IN ({TIMETABLE_DAY_SQL_LIST})
                    THEN RAISE(ABORT, 'Invalid timetable day')
                END;

                SELECT CASE
                    WHEN NOT ({TIMETABLE_LECTURE_BLOCK_SQL_CONDITION})
                    THEN RAISE(ABORT, 'Invalid timetable lecture block')
                END;

                SELECT CASE
                    WHEN NEW.start_time >= NEW.end_time
                    THEN RAISE(ABORT, 'Invalid timetable time range')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND teacher_id IS NULL
                    )
                    THEN RAISE(ABORT, 'Subject group has no assigned teacher')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND is_active = 0
                    )
                    THEN RAISE(ABORT, 'Subject group is inactive')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM teacher_availability
                        JOIN subject_groups
                          ON subject_groups.teacher_id = teacher_availability.teacher_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND teacher_availability.day = NEW.day
                          AND NEW.start_time < teacher_availability.end_time
                          AND teacher_availability.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Teacher is unavailable for this timetable entry')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        JOIN rooms ON rooms.id = NEW.room_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND rooms.capacity >= subject_groups.max_students
                          AND rooms.room_type = subjects.required_room_type
                    )
                    THEN RAISE(ABORT, 'Invalid subject group or room assignment')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        WHERE id != OLD.id
                          AND subject_group_id = NEW.subject_group_id
                          AND day = NEW.day
                    )
                    THEN RAISE(ABORT, 'Subject group is already scheduled on this day')
                END;

                SELECT CASE
                    WHEN (
                        SELECT COUNT(*)
                        FROM timetable
                        WHERE id != OLD.id
                          AND subject_group_id = NEW.subject_group_id
                    ) >= (
                        SELECT subjects.hours_per_week / 2
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        WHERE subject_groups.id = NEW.subject_group_id
                    )
                    THEN RAISE(ABORT, 'Subject group weekly session limit reached')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable AS existing_timetable
                        JOIN subject_groups AS existing_group
                          ON existing_group.id = existing_timetable.subject_group_id
                        WHERE existing_timetable.id != OLD.id
                          AND existing_timetable.day = NEW.day
                          AND (
                              existing_timetable.room_id = NEW.room_id
                              OR existing_timetable.subject_group_id = NEW.subject_group_id
                              OR existing_group.teacher_id = (
                                  SELECT teacher_id
                                  FROM subject_groups
                                  WHERE id = NEW.subject_group_id
                              )
                              OR EXISTS (
                                  SELECT 1
                                  FROM student_subject_group_enrollments AS candidate_students
                                  JOIN student_subject_group_enrollments AS existing_students
                                    ON existing_students.user_id = candidate_students.user_id
                                  WHERE candidate_students.subject_group_id = NEW.subject_group_id
                                    AND existing_students.subject_group_id = existing_timetable.subject_group_id
                              )
                          )
                          AND NEW.start_time < existing_timetable.end_time
                          AND existing_timetable.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Timetable overlap conflict')
                END;
            END
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS validate_timetable_lock
            BEFORE UPDATE OF is_locked ON timetable
            WHEN OLD.is_locked = 0 AND NEW.is_locked = 1
            BEGIN
                SELECT CASE
                    WHEN NEW.day NOT IN ({TIMETABLE_DAY_SQL_LIST})
                    THEN RAISE(ABORT, 'Invalid timetable day')
                END;

                SELECT CASE
                    WHEN NOT ({TIMETABLE_LECTURE_BLOCK_SQL_CONDITION})
                    THEN RAISE(ABORT, 'Invalid timetable lecture block')
                END;

                SELECT CASE
                    WHEN NEW.start_time >= NEW.end_time
                    THEN RAISE(ABORT, 'Invalid timetable time range')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND teacher_id IS NULL
                    )
                    THEN RAISE(ABORT, 'Subject group has no assigned teacher')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM subject_groups
                        WHERE id = NEW.subject_group_id
                          AND is_active = 0
                    )
                    THEN RAISE(ABORT, 'Subject group is inactive')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM teacher_availability
                        JOIN subject_groups
                          ON subject_groups.teacher_id = teacher_availability.teacher_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND teacher_availability.day = NEW.day
                          AND NEW.start_time < teacher_availability.end_time
                          AND teacher_availability.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Teacher is unavailable for this timetable entry')
                END;

                SELECT CASE
                    WHEN NOT EXISTS (
                        SELECT 1
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        JOIN rooms ON rooms.id = NEW.room_id
                        WHERE subject_groups.id = NEW.subject_group_id
                          AND rooms.capacity >= subject_groups.max_students
                          AND rooms.room_type = subjects.required_room_type
                    )
                    THEN RAISE(ABORT, 'Invalid subject group or room assignment')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable
                        WHERE id != OLD.id
                          AND subject_group_id = NEW.subject_group_id
                          AND day = NEW.day
                    )
                    THEN RAISE(ABORT, 'Subject group is already scheduled on this day')
                END;

                SELECT CASE
                    WHEN (
                        SELECT COUNT(*)
                        FROM timetable
                        WHERE subject_group_id = NEW.subject_group_id
                    ) > (
                        SELECT subjects.hours_per_week / 2
                        FROM subject_groups
                        JOIN subjects ON subjects.id = subject_groups.subject_id
                        WHERE subject_groups.id = NEW.subject_group_id
                    )
                    THEN RAISE(ABORT, 'Subject group weekly session limit reached')
                END;

                SELECT CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM timetable AS existing_timetable
                        JOIN subject_groups AS existing_group
                          ON existing_group.id = existing_timetable.subject_group_id
                        WHERE existing_timetable.id != OLD.id
                          AND existing_timetable.day = NEW.day
                          AND (
                              existing_timetable.room_id = NEW.room_id
                              OR existing_timetable.subject_group_id = NEW.subject_group_id
                              OR existing_group.teacher_id = (
                                  SELECT teacher_id
                                  FROM subject_groups
                                  WHERE id = NEW.subject_group_id
                              )
                              OR EXISTS (
                                  SELECT 1
                                  FROM student_subject_group_enrollments AS candidate_students
                                  JOIN student_subject_group_enrollments AS existing_students
                                    ON existing_students.user_id = candidate_students.user_id
                                  WHERE candidate_students.subject_group_id = NEW.subject_group_id
                                    AND existing_students.subject_group_id = existing_timetable.subject_group_id
                              )
                          )
                          AND NEW.start_time < existing_timetable.end_time
                          AND existing_timetable.start_time < NEW.end_time
                    )
                    THEN RAISE(ABORT, 'Timetable overlap conflict')
                END;
            END
        """)

    # მეთოდი საწყისი შენობების ჩასასმელად
    def insert_default_buildings(self, cursor):
        for building in self.DEFAULT_BUILDINGS:
            cursor.execute(
                "INSERT OR IGNORE INTO buildings (name) VALUES (?)",
                (building,)
            )

    # საწყისი ოთახები, საგნები და ჯგუფები მხოლოდ ერთხელ ემატება
    def insert_default_data_once(self, cursor):
        cursor.execute(
            "SELECT 1 FROM seed_history WHERE seed_key = ?",
            (self.DEFAULT_DATA_SEED_KEY,)
        )
        if cursor.fetchone() is not None:
            return

        self.insert_default_buildings(cursor)
        self.insert_default_rooms(cursor)
        self.insert_default_subjects(cursor)
        cursor.execute(
            "INSERT INTO seed_history (seed_key) VALUES (?)",
            (self.DEFAULT_DATA_SEED_KEY,)
        )

    # საწყისი ოთახების საერთო სიას ქმნის ყველა შენობისთვის
    def get_default_rooms(self):
        rooms = []

        for room_number in range(101, 106):
            rooms.append((
                f"Room {room_number}",
                self.DEFAULT_ADMIN_ROOM_CAPACITY,
                ADMINISTRATIVE_ROOM_TYPE,
            ))

        for floor in range(2, 5):
            for room_index in range(1, 11):
                room_number = f"Room {floor}{room_index:02d}"
                if room_index % 2 == 1:
                    rooms.append((
                        room_number,
                        self.DEFAULT_LAB_CAPACITY,
                        COMPUTER_LAB_ROOM_TYPE,
                    ))
                else:
                    rooms.append((
                        room_number,
                        self.DEFAULT_LECTURE_HALL_CAPACITY,
                        LECTURE_HALL_ROOM_TYPE,
                    ))

        return rooms

    # საწყის ოთახებს ამატებს ყველა საწყის შენობაში
    def insert_default_rooms(self, cursor):
        for building_name in self.DEFAULT_BUILDINGS:
            cursor.execute(
                "SELECT id FROM buildings WHERE name = ?",
                (building_name,)
            )
            building = cursor.fetchone()

            if building is None:
                continue

            building_id = building[0]
            for room_number, capacity, room_type in self.get_default_rooms():
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM rooms
                    WHERE building_id = ? AND room_number = ?
                """, (building_id, room_number))
                if cursor.fetchone()[0] > 0:
                    continue

                cursor.execute("""
                    INSERT INTO rooms (room_number, building_id, capacity, room_type)
                    VALUES (?, ?, ?, ?)
                """, (room_number, building_id, capacity, room_type))

    # მეთოდი საწყისი ადმინისტრატორის ჩასასმელად პირველივე გაშვებისთვის
    # საწყისი საგნების შეფასების კომპონენტებს აბრუნებს
    def get_default_subjects(self):
        python_one_components = tuple(
            (f"Task {task_number}", task_number, 8.0)
            for task_number in range(1, 6)
        ) + (
            ("Midterm", 6, 30.0),
            ("Final", 7, 30.0),
        )
        python_two_components = tuple(
            (f"Task {task_number}", task_number, 6.0)
            for task_number in range(1, 6)
        ) + (
            ("Midterm", 6, 30.0),
            ("Final", 7, 40.0),
        )
        calculus_components = (
            ("Activity", 1, 10.0),
            ("Task 1", 2, 10.0),
            ("Task 2", 3, 10.0),
            ("Task 3", 4, 10.0),
            ("Midterm", 5, 30.0),
            ("Final", 6, 30.0),
        )

        return (
            (
                "Python I",
                2,
                COMPUTER_LAB_ROOM_TYPE,
                self.DEFAULT_PYTHON_GROUP_CAPACITY,
                python_one_components,
            ),
            (
                "Python II",
                2,
                COMPUTER_LAB_ROOM_TYPE,
                self.DEFAULT_PYTHON_GROUP_CAPACITY,
                python_two_components,
            ),
            (
                "Calculus I",
                4,
                LECTURE_HALL_ROOM_TYPE,
                self.DEFAULT_CALCULUS_GROUP_CAPACITY,
                calculus_components,
            ),
            (
                "Calculus II",
                4,
                LECTURE_HALL_ROOM_TYPE,
                self.DEFAULT_CALCULUS_GROUP_CAPACITY,
                calculus_components,
            ),
        )

    # საწყის საგნებს, ჯგუფებსა და შეფასების გეგმებს ამატებს
    def insert_default_subjects(self, cursor):
        for (
            subject_name,
            hours_per_week,
            room_type,
            group_capacity,
            components,
        ) in self.get_default_subjects():
            cursor.execute("""
                INSERT OR IGNORE INTO subjects (
                    name,
                    hours_per_week,
                    required_room_type
                )
                VALUES (?, ?, ?)
            """, (subject_name, hours_per_week, room_type))
            cursor.execute(
                "SELECT id FROM subjects WHERE name = ? COLLATE NOCASE",
                (subject_name,)
            )
            subject = cursor.fetchone()
            if subject is None:
                continue

            subject_id = subject[0]
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM subject_score_components
                WHERE subject_id = ?
                """,
                (subject_id,)
            )
            if cursor.fetchone()[0] == 0:
                for component_name, component_order, max_score in components:
                    cursor.execute("""
                        INSERT INTO subject_score_components (
                            subject_id,
                            component_order,
                            name,
                            max_score
                        )
                        VALUES (?, ?, ?, ?)
                    """, (subject_id, component_order, component_name, max_score))

            for group_code in self.DEFAULT_SUBJECT_GROUP_CODES:
                cursor.execute("""
                    INSERT OR IGNORE INTO subject_groups (
                        subject_id,
                        group_code,
                        teacher_id,
                        max_students,
                        is_active
                    )
                    VALUES (?, ?, NULL, ?, 0)
                """, (
                    subject_id,
                    group_code,
                    group_capacity,
                ))

    def insert_default_admin(self, cursor):
        cursor.execute("SELECT COUNT(*) FROM users WHERE username = ?", ("admin",))
        count = cursor.fetchone()[0]

        if count == 0:
            cursor.execute("""
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
            """, ("admin", hash_password("admin123"), "Admin"))
