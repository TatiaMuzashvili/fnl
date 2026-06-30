# მოდულის იმპორტი
from datetime import datetime


# კლასი განრიგში უთანხმოებების პოვნისთვის
class ConflictChecker:
    # კონსტრუქტორი
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # დროის ტექსტს დღის დაწყებიდან გასულ წუთებად გარდაქმნის
    def time_to_minutes(self, time_string):
        time_object = datetime.strptime(time_string, "%H:%M")
        return time_object.hour * 60 + time_object.minute

    # ამოწმებს, იკვეთება თუ არა ორი დროის ინტერვალი
    def times_overlap(self, start1, end1, start2, end2):
        start1 = self.time_to_minutes(start1)
        end1 = self.time_to_minutes(end1)
        start2 = self.time_to_minutes(start2)
        end2 = self.time_to_minutes(end2)
        return start1 < end2 and start2 < end1

    # საგნის ჯგუფისთვის ამოწმებს ოთახს, ლიმიტებს, ხელმისაწვდომობასა და გადაფარვებს
    def check_entry(
        self,
        subject_group_id,
        room_id,
        day,
        start_time,
        end_time,
        exclude_entry_id=None,
        connection=None,
    ):
        # გენერატორს შეუძლია საკუთარი ტრანზაქციის კავშირის გაზიარება
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        cursor = conn.cursor()

        try:
            subject_group = self._fetch_one(
                cursor,
                """
                SELECT subject_groups.group_code,
                       subject_groups.teacher_id,
                       subject_groups.max_students,
                       subjects.name,
                       subjects.hours_per_week,
                       subjects.required_room_type,
                       subject_groups.is_active,
                       teachers.full_name
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                LEFT JOIN teachers ON teachers.id = subject_groups.teacher_id
                WHERE subject_groups.id = ?
                """,
                (subject_group_id,),
            )
            if subject_group is None:
                return True, "The selected subject group no longer exists."

            room = self._fetch_one(
                cursor,
                "SELECT room_number, capacity, room_type FROM rooms WHERE id = ?",
                (room_id,),
            )
            if room is None:
                return True, "The selected room no longer exists."

            (
                group_code,
                teacher_id,
                max_students,
                subject_name,
                hours_per_week,
                required_room_type,
                is_active,
                teacher_name,
            ) = subject_group
            room_number, room_capacity, room_type = room

            # არააქტიური ჯგუფი განრიგში არ უნდა მოხვდეს
            if not is_active:
                return True, f"{subject_name} / {group_code} is inactive."

            # მასწავლებლის გარეშე ჯგუფი განრიგში ვერ დაემატება
            if teacher_id is None:
                return True, f"{subject_name} / {group_code} has no assigned teacher."

            # ოთახი საგნის ტიპსა და ჯგუფის მაქსიმალურ ზომას უნდა შეესაბამებოდეს
            if int(room_capacity) < int(max_students):
                return (
                    True,
                    f"Room {room_number} capacity ({room_capacity}) is smaller than "
                    f"group {group_code} maximum size ({max_students}).",
                )
            if room_type != required_room_type:
                return (
                    True,
                    f"Subject {subject_name} requires a {required_room_type}, "
                    f"but room {room_number} is a {room_type}.",
                )

            hours_per_week = int(hours_per_week)
            if hours_per_week <= 0 or hours_per_week % 2 != 0:
                return True, "Subject hours per week must be positive and divisible by 2."

            # ყოველ საგნის ჯგუფს საკუთარი კვირეული ლიმიტი და დღიური ჩანაწერი აქვს
            query = "SELECT COUNT(*) FROM timetable WHERE subject_group_id = ?"
            values = [subject_group_id]
            if exclude_entry_id is not None:
                query += " AND id != ?"
                values.append(exclude_entry_id)
            cursor.execute(query, values)
            scheduled_sessions = cursor.fetchone()[0]
            sessions_allowed = hours_per_week // 2
            if scheduled_sessions >= sessions_allowed:
                return (
                    True,
                    f"{subject_name} / {group_code} already has {scheduled_sessions} "
                    f"scheduled session(s), matching {hours_per_week} weekly hours.",
                )

            query = """
                SELECT id
                FROM timetable
                WHERE day = ? AND subject_group_id = ?
            """
            values = [day, subject_group_id]
            if exclude_entry_id is not None:
                query += " AND id != ?"
                values.append(exclude_entry_id)
            if self._fetch_one(cursor, query, values) is not None:
                return True, f"{subject_name} / {group_code} is already scheduled on {day}."

            # არსებული განრიგის შემოწმებამდე მასწავლებლის მიუწვდომელ პერიოდს ამოწმებს
            unavailable_period = self._fetch_one(
                cursor,
                """
                SELECT start_time, end_time
                FROM teacher_availability
                WHERE teacher_id = ?
                  AND day = ?
                  AND ? < end_time
                  AND start_time < ?
                LIMIT 1
                """,
                (teacher_id, day, start_time, end_time),
            )
            if unavailable_period is not None:
                unavailable_start, unavailable_end = unavailable_period
                return (
                    True,
                    f"Teacher {teacher_name} is unavailable at "
                    f"{unavailable_start}-{unavailable_end} on {day}.",
                )

            # არჩეულ დღეს დანიშნული ლექციები მასწავლებლისა და საგნის ჯგუფის მონაცემებით იტვირთება
            query = """
                SELECT timetable.id,
                       timetable.subject_group_id,
                       subject_groups.teacher_id,
                       timetable.room_id,
                       timetable.start_time,
                       timetable.end_time,
                       teachers.full_name,
                       subject_groups.group_code,
                       subjects.name,
                       rooms.room_number
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                JOIN subjects ON subjects.id = subject_groups.subject_id
                JOIN teachers ON teachers.id = subject_groups.teacher_id
                JOIN rooms ON rooms.id = timetable.room_id
                WHERE timetable.day = ?
            """
            values = [day]
            if exclude_entry_id is not None:
                query += " AND timetable.id != ?"
                values.append(exclude_entry_id)
            cursor.execute(query, values)

            for lesson in cursor.fetchall():
                (
                    entry_id,
                    existing_subject_group_id,
                    existing_teacher_id,
                    existing_room_id,
                    existing_start_time,
                    existing_end_time,
                    existing_teacher_name,
                    existing_group_code,
                    existing_subject_name,
                    existing_room_number,
                ) = lesson

                if not self.times_overlap(
                    start_time,
                    end_time,
                    existing_start_time,
                    existing_end_time,
                ):
                    continue

                time_text = f"{existing_start_time}-{existing_end_time}"
                if existing_teacher_id == teacher_id:
                    return True, f"Teacher {existing_teacher_name} already has a lecture at {time_text}."
                if existing_subject_group_id == subject_group_id:
                    return True, f"Group {group_code} already has a lecture at {time_text}."
                if existing_room_id == room_id:
                    return True, f"Room {existing_room_number} is already booked at {time_text}."

                # სხვადასხვა საგნის ჯგუფიც კონფლიქტურია, თუ მათ ერთი სტუდენტი მაინც ჰყავთ
                shared_student = self._fetch_one(
                    cursor,
                    """
                    SELECT student_profiles.full_name
                    FROM student_subject_group_enrollments AS selected_group
                    JOIN student_subject_group_enrollments AS existing_group
                      ON existing_group.user_id = selected_group.user_id
                    LEFT JOIN student_profiles
                      ON student_profiles.user_id = selected_group.user_id
                    WHERE selected_group.subject_group_id = ?
                      AND existing_group.subject_group_id = ?
                    LIMIT 1
                    """,
                    (subject_group_id, existing_subject_group_id),
                )
                if shared_student is not None:
                    student_name = shared_student[0] or "An enrolled student"
                    return (
                        True,
                        f"{student_name} also attends {existing_subject_name} / "
                        f"{existing_group_code} at {time_text}.",
                    )

            return False, ""
        finally:
            if owns_connection:
                conn.close()

    # დამხმარე მეთოდი ერთი ჩანაწერის წამოსაღებად
    def _fetch_one(self, cursor, query, values):
        cursor.execute(query, values)
        return cursor.fetchone()
