import sqlite3
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None
    ZoneInfoNotFoundError = ValueError


GEORGIA_UTC_OFFSET_HOURS = 4
NOTIFICATION_TITLE_LIMIT = 150


# აპლიკაციის შიდა შეტყობინებების გაგზავნასა და მიღებას მართავს
class NotificationService:
    EVERYONE_KEY = "everyone"
    ALL_TEACHERS_KEY = "all_teachers"
    ALL_STUDENTS_KEY = "all_students"
    ALL_TEACHERS_AND_STUDENTS_KEY = "all_teachers_and_students"
    ALL_MY_STUDENTS_KEY = "all_my_students"
    ALL_MY_TEACHERS_KEY = "all_my_teachers"

    # ბაზასთან სამუშაო ობიექტს ინახავს
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # ამოწმებს შეუძლია თუ არა მომხმარებელს შეტყობინების გაგზავნა
    def can_send_notifications(self, user):
        return user is not None and user.role in (
            "Admin",
            "Scheduler Manager",
            "Teacher",
            "Student",
        )

    # მიმღებების სიას მიმდინარე მომხმარებლის როლის მიხედვით აბრუნებს
    def get_recipient_options(self, user):
        if user is None or user.user_id is None:
            return []
        if user.role == "Admin":
            users = self._all_other_users(user.user_id)
            options = []
            if users:
                options.append((self.EVERYONE_KEY, "Everyone"))
            options.extend(
                (self._user_key(user_id), self._user_label(display_name, username, role))
                for user_id, username, role, display_name in users
            )
            return options
        if user.role == "Scheduler Manager":
            users = self._all_teachers_students()
            options = []
            if users:
                options.extend([
                    (
                        self.ALL_TEACHERS_AND_STUDENTS_KEY,
                        "All Teachers and Students",
                    ),
                    (self.ALL_TEACHERS_KEY, "All Teachers"),
                    (self.ALL_STUDENTS_KEY, "All Students"),
                ])
            options.extend(
                (self._user_key(user_id), self._user_label(display_name, username, role))
                for user_id, username, role, display_name in users
            )
            return options
        if user.role == "Teacher":
            students = self._teacher_students(user.user_id)
            options = []
            if students:
                options.append((self.ALL_MY_STUDENTS_KEY, "All My Students"))
            options.extend(
                (self._user_key(user_id), self._user_label(display_name, username, role))
                for user_id, username, role, display_name in students
            )
            return options
        if user.role == "Student":
            teachers = self._student_teachers(user.user_id)
            options = []
            if teachers:
                options.append((self.ALL_MY_TEACHERS_KEY, "All My Teachers"))
            options.extend(
                (self._user_key(user_id), self._user_label(display_name, username, role))
                for user_id, username, role, display_name in teachers
            )
            return options
        return []

    # არჩეულ მიმღებებს შეტყობინებას უგზავნის
    def send_notification(
        self,
        user,
        recipient_key,
        title,
        message,
        recipient_text=None,
    ):
        if user is None or user.user_id is None:
            raise ValueError("Current account could not be identified.")
        if not self.can_send_notifications(user):
            raise ValueError("This account cannot send notifications.")

        title = (title or "").strip()
        message = (message or "").strip()
        recipient_key = self._resolve_recipient_key_from_input(
            user,
            recipient_key,
            recipient_text,
        )
        if not recipient_key:
            raise ValueError("Select a notification recipient.")
        if not title:
            raise ValueError("Notification title is required.")
        if len(title) > NOTIFICATION_TITLE_LIMIT:
            raise ValueError(
                f"Notification title cannot exceed {NOTIFICATION_TITLE_LIMIT} characters."
            )
        if not message:
            raise ValueError("Notification message is required.")

        recipient_ids = self._resolve_recipient_ids(user, recipient_key)
        recipient_ids = sorted({recipient_id for recipient_id in recipient_ids if recipient_id != user.user_id})
        if not recipient_ids:
            raise ValueError("No valid notification recipients were found.")

        return self._insert_notifications(
            user.user_id,
            recipient_ids,
            title,
            message,
        )

    # კონკრეტულ მომხმარებელს სისტემური მოქმედებიდან შეტყობინებას უგზავნის
    def send_to_user(
        self,
        sender_user_id,
        recipient_user_id,
        title,
        message,
        connection=None,
    ):
        return self._insert_notifications(
            sender_user_id,
            [recipient_user_id],
            title,
            message,
            connection,
        )

    # ადმინისტრატორებს სისტემურ გაფრთხილებას უგზავნის
    def send_to_admins(
        self,
        sender_user_id,
        title,
        message,
        connection=None,
    ):
        recipient_ids = self._admin_user_ids(sender_user_id, connection)
        return self._insert_notifications(
            sender_user_id,
            recipient_ids,
            title,
            message,
            connection,
        )

    # განრიგის რეგენერაციის შემდეგ დაკავშირებულ მასწავლებლებსა და სტუდენტებს ატყობინებს
    def notify_timetable_regenerated(
        self,
        sender_user,
        scheduled_count,
        locked_count,
        previous_recipient_ids=None,
    ):
        if sender_user is None or sender_user.user_id is None:
            return 0
        current_recipient_ids = self._current_timetable_recipient_ids()
        recipient_ids = set(previous_recipient_ids or [])
        recipient_ids.update(current_recipient_ids)
        recipient_ids.discard(sender_user.user_id)
        if not recipient_ids:
            self._replace_timetable_recipient_snapshot(current_recipient_ids)
            return 0
        message = (
            "The timetable has been regenerated. "
            f"Scheduled sessions: {scheduled_count}. "
            f"Locked lectures preserved: {locked_count}."
        )
        sent_count = self._insert_notifications(
            sender_user.user_id,
            recipient_ids,
            "Timetable Regenerated",
            message,
        )
        self._replace_timetable_recipient_snapshot(current_recipient_ids)
        return sent_count

    # მომხმარებლის მისაღებ შეტყობინებებს აბრუნებს
    def get_inbox(self, user, unread_only=False):
        if user is None or user.user_id is None:
            return []
        conn = self.db_manager.connect()
        try:
            query = """
                SELECT notifications.id,
                       users.username,
                       users.role,
                       CASE
                           WHEN users.role = 'Teacher'
                           THEN COALESCE(teachers.full_name, users.username)
                           WHEN users.role = 'Student'
                           THEN COALESCE(student_profiles.full_name, users.username)
                           ELSE users.username
                       END AS sender_name,
                       notifications.title,
                       notifications.message,
                       notifications.is_read,
                       notifications.created_at
                FROM notifications
                JOIN users ON users.id = notifications.sender_user_id
                LEFT JOIN teacher_accounts
                  ON teacher_accounts.user_id = users.id
                LEFT JOIN teachers ON teachers.id = teacher_accounts.teacher_id
                LEFT JOIN student_profiles
                  ON student_profiles.user_id = users.id
                WHERE notifications.recipient_user_id = ?
            """
            values = [user.user_id]
            if unread_only:
                query += " AND notifications.is_read = 0"
            query += """
                ORDER BY notifications.is_read ASC,
                         notifications.id DESC
            """
            rows = conn.execute(query, values).fetchall()
            return [
                row[:7] + (self._format_local_timestamp(row[7]),)
                for row in rows
            ]
        finally:
            conn.close()

    # მომხმარებლის ყველა შეტყობინებას წაკითხულად ნიშნავს
    def mark_all_as_read(self, user):
        if user is None or user.user_id is None:
            return 0
        conn = self.db_manager.connect()
        try:
            cursor = conn.execute(
                """
                UPDATE notifications
                SET is_read = 1,
                    read_at = CURRENT_TIMESTAMP
                WHERE recipient_user_id = ?
                  AND is_read = 0
                """,
                (user.user_id,),
            )
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ერთი ან რამდენიმე მიმღებისთვის შეტყობინებებს ინახავს
    def _insert_notifications(
        self,
        sender_user_id,
        recipient_ids,
        title,
        message,
        connection=None,
    ):
        title = (title or "").strip()
        message = (message or "").strip()
        if not title:
            raise ValueError("Notification title is required.")
        if len(title) > NOTIFICATION_TITLE_LIMIT:
            raise ValueError(
                f"Notification title cannot exceed {NOTIFICATION_TITLE_LIMIT} characters."
            )
        if not message:
            raise ValueError("Notification message is required.")

        recipient_ids = sorted(
            {
                recipient_id
                for recipient_id in recipient_ids
                if recipient_id is not None and recipient_id != sender_user_id
            }
        )
        if not recipient_ids:
            return 0

        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            conn.executemany(
                """
                INSERT INTO notifications (
                    sender_user_id,
                    recipient_user_id,
                    title,
                    message
                )
                VALUES (?, ?, ?, ?)
                """,
                [
                    (sender_user_id, recipient_id, title, message)
                    for recipient_id in recipient_ids
                ],
            )
            if owns_connection:
                conn.commit()
            return len(recipient_ids)
        except sqlite3.Error:
            if owns_connection:
                conn.rollback()
            raise
        finally:
            if owns_connection:
                conn.close()

    # არჩეულ შეტყობინებას წაკითხულად ნიშნავს
    def mark_as_read(self, user, notification_id):
        if user is None or user.user_id is None:
            return False
        conn = self.db_manager.connect()
        try:
            cursor = conn.execute(
                """
                UPDATE notifications
                SET is_read = 1,
                    read_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND recipient_user_id = ?
                """,
                (notification_id, user.user_id),
            )
            conn.commit()
            return cursor.rowcount > 0
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # მომხმარებლის წაუკითხავი შეტყობინებების რაოდენობას აბრუნებს
    def get_unread_count(self, user):
        if user is None or user.user_id is None:
            return 0
        conn = self.db_manager.connect()
        try:
            return conn.execute(
                """
                SELECT COUNT(*)
                FROM notifications
                WHERE recipient_user_id = ?
                  AND is_read = 0
                """,
                (user.user_id,),
            ).fetchone()[0]
        except sqlite3.Error:
            return 0
        finally:
            conn.close()

    # მიმდინარე განრიგის მიმღებებს გარე კოდისთვისაც აბრუნებს
    def get_timetable_recipient_ids(self, sender_user_id):
        if sender_user_id is None:
            return []
        recipient_ids = set(self._snapshot_timetable_recipient_ids())
        recipient_ids.update(self._current_timetable_recipient_ids())
        recipient_ids.discard(sender_user_id)
        return sorted(recipient_ids)

    # როლის მიხედვით არჩეულ მიმღებს რეალურ user_id-ებად გარდაქმნის
    def _resolve_recipient_ids(self, user, recipient_key):
        if user.role == "Admin" and recipient_key == self.EVERYONE_KEY:
            return [row[0] for row in self._all_other_users(user.user_id)]
        if user.role == "Scheduler Manager":
            if recipient_key == self.ALL_TEACHERS_AND_STUDENTS_KEY:
                return [row[0] for row in self._all_teachers_students()]
            if recipient_key == self.ALL_TEACHERS_KEY:
                return [row[0] for row in self._all_teachers()]
            if recipient_key == self.ALL_STUDENTS_KEY:
                return [row[0] for row in self._all_students()]
        if user.role == "Teacher" and recipient_key == self.ALL_MY_STUDENTS_KEY:
            return [row[0] for row in self._teacher_students(user.user_id)]
        if user.role == "Student" and recipient_key == self.ALL_MY_TEACHERS_KEY:
            return [row[0] for row in self._student_teachers(user.user_id)]

        recipient_id = self._parse_user_key(recipient_key)
        if recipient_id is None:
            raise ValueError("Invalid notification recipient.")

        allowed_ids = {
            self._parse_user_key(option_key)
            for option_key, _label in self.get_recipient_options(user)
            if option_key.startswith("user:")
        }
        if recipient_id not in allowed_ids:
            raise ValueError("This recipient is not available for your account.")
        return [recipient_id]

    # ჩაწერილი მიმღების ტექსტს dropdown-ის დაშვებულ არჩევანზე აბამს
    def _resolve_recipient_key_from_input(
        self,
        user,
        recipient_key,
        recipient_text,
    ):
        if recipient_key:
            return recipient_key

        recipient_text = (recipient_text or "").strip()
        if not recipient_text:
            return None

        normalized_text = self._normalize_recipient_search_text(recipient_text)
        placeholder_values = {
            self._normalize_recipient_search_text("Select Recipient"),
            self._normalize_recipient_search_text("Select or type recipient"),
        }
        if normalized_text in placeholder_values:
            return None

        exact_matches = []
        partial_matches = []
        for option_key, label in self.get_recipient_options(user):
            normalized_key = self._normalize_recipient_search_text(option_key)
            normalized_label = self._normalize_recipient_search_text(label)
            if normalized_text in (normalized_key, normalized_label):
                exact_matches.append(option_key)
            elif normalized_text in normalized_label:
                partial_matches.append(option_key)

        matches = exact_matches or partial_matches
        unique_matches = sorted(set(matches))
        if len(unique_matches) == 1:
            return unique_matches[0]
        if len(unique_matches) > 1:
            raise ValueError(
                "Multiple recipients match that text. Type more of the name or username."
            )
        raise ValueError("Recipient was not found or is not available for your account.")

    # ყველა სხვა ანგარიშს აბრუნებს ადმინისტრატორისთვის
    def _all_other_users(self, sender_user_id):
        return self._fetch_users(
            """
            SELECT users.id,
                   users.username,
                   users.role,
                   CASE
                       WHEN users.role = 'Teacher'
                       THEN COALESCE(teachers.full_name, users.username)
                       WHEN users.role = 'Student'
                       THEN COALESCE(student_profiles.full_name, users.username)
                       ELSE users.username
                   END AS display_name
            FROM users
            LEFT JOIN teacher_accounts ON teacher_accounts.user_id = users.id
            LEFT JOIN teachers ON teachers.id = teacher_accounts.teacher_id
            LEFT JOIN student_profiles ON student_profiles.user_id = users.id
            WHERE users.id != ?
            ORDER BY users.role ASC,
                     display_name ASC,
                     users.id ASC
            """,
            (sender_user_id,),
        )

    # მენეჯერისთვის ყველა მასწავლებელსა და სტუდენტს აბრუნებს
    def _all_teachers_students(self):
        return self._fetch_users(
            """
            SELECT users.id,
                   users.username,
                   users.role,
                   CASE
                       WHEN users.role = 'Teacher'
                       THEN COALESCE(teachers.full_name, users.username)
                       WHEN users.role = 'Student'
                       THEN COALESCE(student_profiles.full_name, users.username)
                       ELSE users.username
                   END AS display_name
            FROM users
            LEFT JOIN teacher_accounts ON teacher_accounts.user_id = users.id
            LEFT JOIN teachers ON teachers.id = teacher_accounts.teacher_id
            LEFT JOIN student_profiles ON student_profiles.user_id = users.id
            WHERE users.role IN ('Teacher', 'Student')
            ORDER BY users.role ASC,
                     display_name ASC,
                     users.id ASC
            """,
            (),
        )

    # ყველა მასწავლებლის ანგარიშს აბრუნებს
    def _all_teachers(self):
        return [
            row for row in self._all_teachers_students()
            if row[2] == "Teacher"
        ]

    # ყველა სტუდენტის ანგარიშს აბრუნებს
    def _all_students(self):
        return [
            row for row in self._all_teachers_students()
            if row[2] == "Student"
        ]

    # ყველა ადმინისტრატორის ანგარიშის user_id-ს აბრუნებს
    def _admin_user_ids(self, sender_user_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT id
                FROM users
                WHERE role = 'Admin'
                  AND id != ?
                ORDER BY id ASC
                """,
                (sender_user_id,),
            ).fetchall()
            return [row[0] for row in rows]
        finally:
            if owns_connection:
                conn.close()

    # მასწავლებლის სტუდენტებს აბრუნებს
    def _teacher_students(self, teacher_user_id):
        return self._fetch_users(
            """
            SELECT DISTINCT users.id,
                   users.username,
                   users.role,
                   COALESCE(student_profiles.full_name, users.username) AS display_name
            FROM users
            JOIN student_profiles ON student_profiles.user_id = users.id
            JOIN student_subject_group_enrollments
              ON student_subject_group_enrollments.user_id = users.id
            JOIN subject_groups
              ON subject_groups.id = student_subject_group_enrollments.subject_group_id
            JOIN teacher_accounts
              ON teacher_accounts.teacher_id = subject_groups.teacher_id
            WHERE teacher_accounts.user_id = ?
              AND users.role = 'Student'
            ORDER BY display_name ASC,
                     users.id ASC
            """,
            (teacher_user_id,),
        )

    # სტუდენტის მასწავლებლებს აბრუნებს
    def _student_teachers(self, student_user_id):
        return self._fetch_users(
            """
            SELECT DISTINCT users.id,
                   users.username,
                   users.role,
                   COALESCE(teachers.full_name, users.username) AS display_name
            FROM users
            JOIN teacher_accounts ON teacher_accounts.user_id = users.id
            JOIN teachers ON teachers.id = teacher_accounts.teacher_id
            JOIN subject_groups ON subject_groups.teacher_id = teachers.id
            JOIN student_subject_group_enrollments
              ON student_subject_group_enrollments.subject_group_id = subject_groups.id
            WHERE student_subject_group_enrollments.user_id = ?
              AND users.role = 'Teacher'
            ORDER BY display_name ASC,
                     users.id ASC
            """,
            (student_user_id,),
        )

    # მიმდინარე განრიგთან დაკავშირებული მასწავლებლებისა და სტუდენტების user_id-ებს აბრუნებს
    # მიმდინარე განრიგის ცოცხალ მიმღებებს აბრუნებს
    def _current_timetable_recipient_ids(self):
        conn = self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT teacher_accounts.user_id
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = subject_groups.teacher_id
                UNION

                SELECT DISTINCT student_subject_group_enrollments.user_id
                FROM timetable
                JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id =
                     timetable.subject_group_id
                """,
            ).fetchall()
            return [row[0] for row in rows if row[0] is not None]
        finally:
            conn.close()

    # ბოლო წარმატებული განრიგის მიმღებების სურათს აბრუნებს
    def _snapshot_timetable_recipient_ids(self):
        conn = self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT user_id
                FROM timetable_notification_recipients
                ORDER BY user_id ASC
                """
            ).fetchall()
            return [row[0] for row in rows]
        finally:
            conn.close()

    # წარმატებული რეგენერაციის შემდეგ მიმღებების სურათს ახლით ცვლის
    def _replace_timetable_recipient_snapshot(self, recipient_ids):
        conn = self.db_manager.connect()
        try:
            conn.execute("DELETE FROM timetable_notification_recipients")
            conn.executemany(
                """
                INSERT INTO timetable_notification_recipients (user_id)
                VALUES (?)
                """,
                [(recipient_id,) for recipient_id in sorted(set(recipient_ids))],
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # SQLite UTC დროს საქართველოს ადგილობრივ დროდ აჩვენებს
    def _format_local_timestamp(self, value):
        if not value:
            return ""
        try:
            utc_time = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
            utc_time = utc_time.replace(tzinfo=timezone.utc)
            if ZoneInfo is not None:
                try:
                    local_time = utc_time.astimezone(ZoneInfo("Asia/Tbilisi"))
                except ZoneInfoNotFoundError:
                    local_time = utc_time.astimezone(
                        timezone(timedelta(hours=GEORGIA_UTC_OFFSET_HOURS))
                    )
            else:
                local_time = utc_time.astimezone(
                    timezone(timedelta(hours=GEORGIA_UTC_OFFSET_HOURS))
                )
            return local_time.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            return value

    # მომხმარებლების სიის საერთო წამოღება
    def _fetch_users(self, query, values):
        conn = self.db_manager.connect()
        try:
            return conn.execute(query, values).fetchall()
        finally:
            conn.close()

    # dropdown-ში გამოსაჩენ სახელს ამზადებს
    def _user_label(self, display_name, username, role):
        return f"{display_name} ({role}, {username})"

    # user_id-ს dropdown-ის გასაღებად გარდაქმნის
    def _user_key(self, user_id):
        return f"user:{user_id}"

    # მიმღების ძებნისთვის ტექსტს ერთნაირ ფორმატში გადაჰყავს
    def _normalize_recipient_search_text(self, value):
        return " ".join(str(value or "").strip().lower().split())

    # dropdown-ის გასაღებიდან user_id-ს იღებს
    def _parse_user_key(self, recipient_key):
        if not str(recipient_key).startswith("user:"):
            return None
        try:
            return int(str(recipient_key).split(":", 1)[1])
        except ValueError:
            return None
