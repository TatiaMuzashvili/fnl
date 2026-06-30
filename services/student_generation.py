import argparse
import os
import random
import re
import sqlite3

from faker import Faker
from faker.config import AVAILABLE_LOCALES

from database.database_manager import DatabaseManager
from security.passwords import hash_password


# ქართული სახელის ლათინურ იდენტიფიკატორად გარდაქმნის ცხრილი
GEORGIAN_TRANSLITERATION = str.maketrans(
    {
        "ა": "a", "ბ": "b", "გ": "g", "დ": "d", "ე": "e", "ვ": "v",
        "ზ": "z", "თ": "t", "ი": "i", "კ": "k", "ლ": "l", "მ": "m",
        "ნ": "n", "ო": "o", "პ": "p", "ჟ": "zh", "რ": "r", "ს": "s",
        "ტ": "t", "უ": "u", "ფ": "p", "ქ": "k", "ღ": "gh", "ყ": "q",
        "შ": "sh", "ჩ": "ch", "ც": "ts", "ძ": "dz", "წ": "ts",
        "ჭ": "ch", "ხ": "kh", "ჯ": "j", "ჰ": "h",
    }
)


# სრული სახელიდან ქმნის ერთმანეთთან შესაბამის უნიკალურ username-სა და email-ს
def person_identity(
    full_name,
    existing_usernames,
    existing_emails,
    email_domain,
    fallback_name,
):
    transliterated_name = full_name.translate(GEORGIAN_TRANSLITERATION).lower()
    base_username = re.sub(r"[^a-z0-9]+", ".", transliterated_name).strip(".")
    if not base_username:
        base_username = fallback_name

    suffix = 1
    while suffix <= 1000:
        username = base_username if suffix == 1 else f"{base_username}.{suffix}"
        email = f"{username}@{email_domain}"
        if username not in existing_usernames and email not in existing_emails:
            existing_usernames.add(username)
            existing_emails.add(email)
            return username, email
        suffix += 1

    raise RuntimeError("Could not generate a unique account identity.")


# ქმნის სტუდენტის ანგარიშებს, პროფილებსა და საგნის ჯგუფების არჩევანს
def seed_students(
    db_manager,
    count=30,
    locale="ka_GE",
    password="student123",
    min_subjects=1,
    max_subjects=4,
    random_seed=None,
):
    if count <= 0:
        raise ValueError("Student count must be positive.")
    if min_subjects < 0 or max_subjects < min_subjects:
        raise ValueError("Subject enrollment limits are invalid.")

    selected_locale = locale if locale in AVAILABLE_LOCALES else "en_US"
    fake = Faker(selected_locale)
    randomizer = random.Random(random_seed)
    if random_seed is not None:
        fake.seed_instance(random_seed)

    conn = db_manager.connect()
    try:
        cursor = conn.cursor()
        subject_ids = [
            row[0]
            for row in cursor.execute(
                """
                SELECT DISTINCT subject_id
                FROM subject_groups
                WHERE is_active = 1
                ORDER BY subject_id ASC
                """
            ).fetchall()
        ]
        usernames = {
            row[0] for row in cursor.execute("SELECT username FROM users").fetchall()
        }
        emails = {
            row[0]
            for row in cursor.execute("SELECT email FROM student_profiles").fetchall()
        }
        created_students = []

        # თითოეული სტუდენტი იღებს ანგარიშს, პროფილსა და შემთხვევით საგნებს
        for _ in range(count):
            full_name = fake.name()
            username, email = person_identity(
                full_name,
                usernames,
                emails,
                "students.university.ge",
                "student",
            )
            phone = fake.phone_number()

            cursor.execute(
                """
                INSERT INTO users (username, password, role)
                VALUES (?, ?, 'Student')
                """,
                (username, hash_password(password)),
            )
            user_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO student_profiles (user_id, full_name, email, phone)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, full_name, email, phone),
            )

            enrollment_count = 0
            if subject_ids:
                highest_count = min(max_subjects, len(subject_ids))
                lowest_count = min(min_subjects, highest_count)
                target_count = randomizer.randint(lowest_count, highest_count)
                for subject_id in randomizer.sample(subject_ids, target_count):
                    available_groups = [
                        row[0]
                        for row in cursor.execute(
                            """
                            SELECT subject_groups.id
                            FROM subject_groups
                            LEFT JOIN student_subject_group_enrollments
                              ON student_subject_group_enrollments.subject_group_id = subject_groups.id
                            WHERE subject_groups.subject_id = ?
                              AND subject_groups.is_active = 1
                            GROUP BY subject_groups.id, subject_groups.max_students
                            HAVING COUNT(student_subject_group_enrollments.user_id)
                                   < subject_groups.max_students
                            ORDER BY subject_groups.id ASC
                            """,
                            (subject_id,),
                        ).fetchall()
                    ]
                    if not available_groups:
                        continue
                    randomizer.shuffle(available_groups)
                    for subject_group_id in available_groups:
                        try:
                            cursor.execute(
                                """
                                INSERT INTO student_subject_group_enrollments (
                                    user_id, subject_group_id
                                )
                                VALUES (?, ?)
                                """,
                                (user_id, subject_group_id),
                            )
                        except sqlite3.IntegrityError:
                            # უკვე არსებულ განრიგთან კონფლიქტისას იმავე საგნის სხვა ჯგუფს ცდის
                            continue
                        enrollment_count += 1
                        break

            created_students.append(
                {
                    "user_id": user_id,
                    "username": username,
                    "full_name": full_name,
                    "email": email,
                    "subject_group_count": enrollment_count,
                }
            )

        conn.commit()
        return created_students
    except (sqlite3.Error, ValueError, RuntimeError):
        conn.rollback()
        raise
    finally:
        conn.close()


# ბრძანების ხაზის პარამეტრებს ამზადებს
def build_parser():
    parser = argparse.ArgumentParser(
        description="Generate Faker student accounts and subject-group enrollments."
    )
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--database", default=DatabaseManager.DB_NAME)
    parser.add_argument("--locale", default="ka_GE")
    parser.add_argument("--password", default="student123")
    parser.add_argument("--min-subjects", type=int, default=1)
    parser.add_argument("--max-subjects", type=int, default=4)
    parser.add_argument("--seed", type=int)
    return parser


# სკრიპტს მითითებულ ახალ ან მიმდინარე ბაზაზე უშვებს
def main():
    args = build_parser().parse_args()
    db_path = os.path.abspath(args.database)
    students = seed_students(
        DatabaseManager(db_path),
        count=args.count,
        locale=args.locale,
        password=args.password,
        min_subjects=args.min_subjects,
        max_subjects=args.max_subjects,
        random_seed=args.seed,
    )
    print(f"Created {len(students)} student account(s) in {db_path}.")
    print(f"Shared password: {args.password}")
    if not any(student["subject_group_count"] for student in students):
        print("No enrollments were added because no active subject groups had free places.")


if __name__ == "__main__":
    main()
