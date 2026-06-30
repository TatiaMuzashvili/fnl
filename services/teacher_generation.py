import argparse
import os
import sqlite3

from faker import Faker
from faker.config import AVAILABLE_LOCALES

from database.database_manager import DatabaseManager
from security.passwords import hash_password
from services.student_generation import person_identity


# ქმნის მასწავლებლის პროფილებსა და მათთან დაკავშირებულ login ანგარიშებს
def seed_teachers(
    db_manager,
    count=15,
    locale="ka_GE",
    password="teacher123",
    random_seed=None,
):
    if count <= 0:
        raise ValueError("Teacher count must be positive.")

    selected_locale = locale if locale in AVAILABLE_LOCALES else "en_US"
    fake = Faker(selected_locale)
    if random_seed is not None:
        fake.seed_instance(random_seed)

    conn = db_manager.connect()
    try:
        cursor = conn.cursor()
        usernames = {
            row[0] for row in cursor.execute("SELECT username FROM users").fetchall()
        }
        emails = {
            row[0]
            for row in cursor.execute(
                "SELECT email FROM teachers WHERE email IS NOT NULL"
            ).fetchall()
        }
        created_teachers = []

        # თითოეულ მასწავლებელს ქმნის პროფილით, ჰეშირებული პაროლითა და კავშირით
        for _ in range(count):
            full_name = fake.name()
            username, email = person_identity(
                full_name,
                usernames,
                emails,
                "faculty.university.ge",
                "teacher",
            )
            phone = fake.phone_number()

            cursor.execute(
                """
                INSERT INTO users (username, password, role)
                VALUES (?, ?, 'Teacher')
                """,
                (username, hash_password(password)),
            )
            user_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO teachers (full_name, email, phone)
                VALUES (?, ?, ?)
                """,
                (full_name, email, phone),
            )
            teacher_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO teacher_accounts (user_id, teacher_id)
                VALUES (?, ?)
                """,
                (user_id, teacher_id),
            )

            created_teachers.append(
                {
                    "user_id": user_id,
                    "teacher_id": teacher_id,
                    "username": username,
                    "full_name": full_name,
                    "email": email,
                }
            )

        conn.commit()
        return created_teachers
    except (sqlite3.Error, ValueError, RuntimeError):
        conn.rollback()
        raise
    finally:
        conn.close()


# ბრძანების ხაზის პარამეტრებს ამზადებს
def build_parser():
    parser = argparse.ArgumentParser(
        description="Generate Faker teacher profiles and linked login accounts."
    )
    parser.add_argument("--count", type=int, default=15)
    parser.add_argument("--database", default=DatabaseManager.DB_NAME)
    parser.add_argument("--locale", default="ka_GE")
    parser.add_argument("--password", default="teacher123")
    parser.add_argument("--seed", type=int)
    return parser


# სკრიპტს მითითებულ ახალ ან მიმდინარე ბაზაზე უშვებს
def main():
    args = build_parser().parse_args()
    db_path = os.path.abspath(args.database)
    teachers = seed_teachers(
        DatabaseManager(db_path),
        count=args.count,
        locale=args.locale,
        password=args.password,
        random_seed=args.seed,
    )
    print(f"Created {len(teachers)} teacher account(s) in {db_path}.")
    print(f"Shared password: {args.password}")


if __name__ == "__main__":
    main()
