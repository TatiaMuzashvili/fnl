# მოდულის იმპორტი
import sqlite3

from services.conflict_checker import ConflictChecker


# დღეები
DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]

# აკადემიური საათები
ACADEMIC_SLOTS = [
    ("09:00", "09:50"),
    ("10:00", "10:50"),
    ("11:00", "11:50"),
    ("12:00", "12:50"),
    ("13:00", "13:50"),
    ("14:00", "14:50"),
    ("15:00", "15:50"),
    ("16:00", "16:50"),
    ("17:00", "17:50"),
    ("18:00", "18:50"),
    ("19:00", "19:50"),
    ("20:00", "20:50"),
]


# ორი მიმდევრული აკადემიური საათისგან ლექციის ბლოკებს ქმნის
def get_two_hour_blocks():
    blocks = []
    for index in range(len(ACADEMIC_SLOTS) - 1):
        blocks.append((ACADEMIC_SLOTS[index][0], ACADEMIC_SLOTS[index + 1][1]))
    return blocks


LECTURE_BLOCKS = get_two_hour_blocks()


# კვირაში საჭირო ორსაათიანი ლექციების რაოდენობას აბრუნებს
def calculate_sessions_needed(hours_per_week):
    return hours_per_week // 2


# PDF-სა და აპლიკაციაში ლექციის ორ აკადემიურ ხაზად საჩვენებლად გამოიყენება
def format_lecture_time(start_time, end_time):
    for index in range(len(ACADEMIC_SLOTS) - 1):
        first_slot = ACADEMIC_SLOTS[index]
        second_slot = ACADEMIC_SLOTS[index + 1]
        if first_slot[0] == start_time and second_slot[1] == end_time:
            return f"{first_slot[0]}-{first_slot[1]}\n{second_slot[0]}-{second_slot[1]}"
    return f"{start_time}-{end_time}"


# კლასი განრიგის ავტომატურად გენერირებისთვის
class ScheduleGenerator:
    # კონსტრუქტორი ბაზასა და კონფლიქტების შემმოწმებელს ამზადებს
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.conflict_checker = ConflictChecker(db_manager)

    # თითოეული საგნის ჯგუფისთვის სრულ განრიგს ქმნის
    def generate(self):
        subject_groups = self._load_subject_groups()
        rooms = self._load_rooms()
        scheduled_count = 0
        locked_count = 0
        unscheduled = []

        # ახალი განრიგი ერთ ტრანზაქციაში იქმნება და არასრული შედეგისას ძველი აღდგება
        conn = self.db_manager.connect()
        try:
            conn.execute("BEGIN")
            locked_count = conn.execute(
                "SELECT COUNT(*) FROM timetable WHERE is_locked = 1"
            ).fetchone()[0]
            locked_errors = self._validate_locked_entries(conn)
            if locked_errors:
                conn.rollback()
                return {
                    "scheduled_count": 0,
                    "locked_count": locked_count,
                    "timetable_replaced": False,
                    "unscheduled": locked_errors,
                }

            # აუცილებელი მონაცემების არქონისას არსებული განრიგი უცვლელი რჩება
            if not subject_groups:
                conn.rollback()
                return {
                    "scheduled_count": 0,
                    "locked_count": locked_count,
                    "timetable_replaced": False,
                    "unscheduled": [
                        {
                            "subject": "All subject groups",
                            "reason": "No active subject groups are available.",
                        }
                    ],
                }
            if not rooms:
                conn.rollback()
                return {
                    "scheduled_count": 0,
                    "locked_count": locked_count,
                    "timetable_replaced": False,
                    "unscheduled": [
                        {
                            "subject": "All subject groups",
                            "reason": "No rooms are available.",
                        }
                    ],
                }

            conn.execute("DELETE FROM timetable WHERE is_locked = 0")

            for subject_group in subject_groups:
                hours_per_week = int(subject_group["hours_per_week"])
                display_name = self._display_name(subject_group)
                if hours_per_week <= 0 or hours_per_week % 2 != 0:
                    unscheduled.append(
                        {
                            "subject": display_name,
                            "reason": "Hours per week must be positive and divisible by 2.",
                        }
                    )
                    continue

                sessions_needed = calculate_sessions_needed(hours_per_week)
                locked_sessions = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM timetable
                    WHERE subject_group_id = ?
                      AND is_locked = 1
                    """,
                    (subject_group["id"],),
                ).fetchone()[0]
                if locked_sessions > sessions_needed:
                    unscheduled.append(
                        {
                            "subject": display_name,
                            "reason": (
                                f"{locked_sessions} locked session(s) already exceed "
                                f"the weekly limit of {sessions_needed}."
                            ),
                        }
                    )
                    continue
                remaining_sessions = sessions_needed - locked_sessions
                if remaining_sessions == 0:
                    continue
                if subject_group["teacher_id"] is None:
                    unscheduled.append(
                        {
                            "subject": display_name,
                            "reason": "No teacher is assigned to this subject group.",
                        }
                    )
                    continue

                for session_number in range(1, remaining_sessions + 1):
                    scheduled, failure_reason = self._schedule_one_session(
                        subject_group,
                        rooms,
                        conn,
                    )
                    if scheduled:
                        scheduled_count += 1
                    else:
                        unscheduled.append(
                            {
                                "subject": display_name,
                                "reason": f"Session {session_number}: {failure_reason}",
                            }
                        )

            if unscheduled:
                conn.rollback()
                timetable_replaced = False
            else:
                conn.commit()
                timetable_replaced = True
        except (sqlite3.Error, ValueError):
            conn.rollback()
            raise
        finally:
            conn.close()

        return {
            "scheduled_count": scheduled_count,
            "locked_count": locked_count,
            "timetable_replaced": timetable_replaced,
            "unscheduled": unscheduled,
        }

    # ჩაკეტილ ლექციებს რეგენერაციამდე ამოწმებს, რადგან ისინი უცვლელად უნდა დარჩეს
    def _validate_locked_entries(self, connection):
        rows = connection.execute(
            """
            SELECT timetable.id,
                   timetable.subject_group_id,
                   timetable.room_id,
                   timetable.day,
                   timetable.start_time,
                   timetable.end_time,
                   subject_groups.group_code,
                   subject_groups.teacher_id,
                   subject_groups.max_students,
                   subject_groups.is_active,
                   subjects.name,
                   subjects.hours_per_week,
                   subjects.required_room_type,
                   rooms.room_number,
                   rooms.capacity,
                   rooms.room_type,
                   teachers.full_name
            FROM timetable
            JOIN subject_groups
              ON subject_groups.id = timetable.subject_group_id
            JOIN subjects ON subjects.id = subject_groups.subject_id
            JOIN rooms ON rooms.id = timetable.room_id
            LEFT JOIN teachers ON teachers.id = subject_groups.teacher_id
            WHERE timetable.is_locked = 1
            ORDER BY timetable.id ASC
            """
        ).fetchall()
        problems = []
        allowed_blocks = set(LECTURE_BLOCKS)
        reported_weekly_groups = set()
        reported_daily_groups = set()

        for row in rows:
            (
                entry_id,
                subject_group_id,
                _room_id,
                day,
                start_time,
                end_time,
                group_code,
                teacher_id,
                max_students,
                is_active,
                subject_name,
                hours_per_week,
                required_room_type,
                room_number,
                room_capacity,
                room_type,
                teacher_name,
            ) = row
            display_name = f"{subject_name} / {group_code} (locked #{entry_id})"

            if day not in DAYS:
                problems.append({
                    "subject": display_name,
                    "reason": f"Locked lecture has invalid day '{day}'.",
                })
            if (start_time, end_time) not in allowed_blocks:
                problems.append({
                    "subject": display_name,
                    "reason": (
                        f"Locked lecture has invalid time block "
                        f"{start_time}-{end_time}."
                    ),
                })
            if not is_active:
                problems.append({
                    "subject": display_name,
                    "reason": "Locked lecture belongs to an inactive subject group.",
                })
            if teacher_id is None:
                problems.append({
                    "subject": display_name,
                    "reason": "Locked lecture's subject group has no assigned teacher.",
                })
            if int(room_capacity) < int(max_students):
                problems.append({
                    "subject": display_name,
                    "reason": (
                        f"Room {room_number} capacity ({room_capacity}) is smaller "
                        f"than group maximum size ({max_students})."
                    ),
                })
            if room_type != required_room_type:
                problems.append({
                    "subject": display_name,
                    "reason": (
                        f"Room {room_number} is a {room_type}, but the subject now "
                        f"requires a {required_room_type}."
                    ),
                })

            hours_per_week = int(hours_per_week)
            if hours_per_week <= 0 or hours_per_week % 2 != 0:
                problems.append({
                    "subject": display_name,
                    "reason": "Subject hours per week must be positive and divisible by 2.",
                })
                continue

            sessions_allowed = calculate_sessions_needed(hours_per_week)
            locked_sessions = connection.execute(
                """
                SELECT COUNT(*)
                FROM timetable
                WHERE is_locked = 1 AND subject_group_id = ?
                """,
                (subject_group_id,),
            ).fetchone()[0]
            if (
                locked_sessions > sessions_allowed
                and subject_group_id not in reported_weekly_groups
            ):
                reported_weekly_groups.add(subject_group_id)
                problems.append({
                    "subject": display_name,
                    "reason": (
                        f"{locked_sessions} locked session(s) exceed the weekly "
                        f"limit of {sessions_allowed}."
                    ),
                })

            locked_on_day = connection.execute(
                """
                SELECT COUNT(*)
                FROM timetable
                WHERE is_locked = 1
                  AND subject_group_id = ?
                  AND day = ?
                """,
                (subject_group_id, day),
            ).fetchone()[0]
            daily_key = (subject_group_id, day)
            if locked_on_day > 1 and daily_key not in reported_daily_groups:
                reported_daily_groups.add(daily_key)
                problems.append({
                    "subject": display_name,
                    "reason": f"More than one locked lecture exists on {day}.",
                })

            if teacher_id is not None and day in DAYS:
                unavailable_period = connection.execute(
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
                ).fetchone()
                if unavailable_period is not None:
                    unavailable_start, unavailable_end = unavailable_period
                    teacher_label = teacher_name or "Assigned teacher"
                    problems.append({
                        "subject": display_name,
                        "reason": (
                            f"{teacher_label} is unavailable at "
                            f"{unavailable_start}-{unavailable_end} on {day}."
                        ),
                    })

        return problems

    # საგნის ჯგუფებს მასწავლებლისა და საგნის მონაცემებთან ერთად ტვირთავს
    def _load_subject_groups(self):
        conn = self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT subject_groups.id,
                       subject_groups.group_code,
                       subject_groups.teacher_id,
                       subject_groups.max_students,
                       subjects.id,
                       subjects.name,
                       subjects.hours_per_week,
                       subjects.required_room_type
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                LEFT JOIN teachers ON teachers.id = subject_groups.teacher_id
                WHERE subject_groups.is_active = 1
                ORDER BY subject_groups.max_students DESC,
                         subjects.id ASC,
                         subject_groups.id ASC
                """
            ).fetchall()
            return [
                {
                    "id": row[0],
                    "group_code": row[1],
                    "teacher_id": row[2],
                    "max_students": row[3],
                    "subject_id": row[4],
                    "name": row[5],
                    "hours_per_week": row[6],
                    "required_room_type": row[7],
                }
                for row in rows
            ]
        finally:
            conn.close()

    # ოთახებს პატარა ტევადობიდან დიდისკენ ტვირთავს
    def _load_rooms(self):
        conn = self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT id, room_number, capacity, room_type
                FROM rooms
                ORDER BY capacity ASC, id ASC
                """
            ).fetchall()
            return [
                {
                    "id": row[0],
                    "room_number": row[1],
                    "capacity": row[2],
                    "room_type": row[3],
                }
                for row in rows
            ]
        finally:
            conn.close()

    # ერთი საგნის ჯგუფის ერთ სესიას ათავსებს და წარუმატებლობის ზუსტ მიზეზს აბრუნებს
    def _schedule_one_session(self, subject_group, rooms, connection):
        required_room_type = subject_group["required_room_type"]
        maximum_students = int(subject_group["max_students"])
        rooms_of_required_type = [
            room for room in rooms if room["room_type"] == required_room_type
        ]
        if not rooms_of_required_type:
            return (
                False,
                f"no room of the required type '{required_room_type}' exists.",
            )

        compatible_rooms = [
            room
            for room in rooms_of_required_type
            if int(room["capacity"]) >= maximum_students
        ]
        if not compatible_rooms:
            largest_capacity = max(
                int(room["capacity"]) for room in rooms_of_required_type
            )
            return (
                False,
                f"'{required_room_type}' rooms exist, but the largest capacity is "
                f"{largest_capacity}; this group requires {maximum_students} seats.",
            )

        # უკვე გამოყენებულ დღეებს გამოტოვებს, რადგან ერთი ჯგუფი დღეში ერთხელ ინიშნება
        scheduled_days = {
            row[0]
            for row in connection.execute(
                """
                SELECT day
                FROM timetable
                WHERE subject_group_id = ?
                """,
                (subject_group["id"],),
            ).fetchall()
        }
        if len(scheduled_days) >= len(DAYS):
            return False, "the group already has a lecture on every teaching day."

        blockers = set()
        for day in DAYS:
            if day in scheduled_days:
                continue
            for start_time, end_time in LECTURE_BLOCKS:
                for room in compatible_rooms:
                    has_conflict, conflict_message = self.conflict_checker.check_entry(
                        subject_group_id=subject_group["id"],
                        room_id=room["id"],
                        day=day,
                        start_time=start_time,
                        end_time=end_time,
                        connection=connection,
                    )
                    if has_conflict:
                        blockers.add(self._classify_conflict(conflict_message))
                        continue

                    connection.execute(
                        """
                        INSERT INTO timetable (
                            subject_group_id, room_id, day, start_time, end_time
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            subject_group["id"],
                            room["id"],
                            day,
                            start_time,
                            end_time,
                        ),
                    )
                    return True, ""

        return False, self._summarize_blockers(blockers)

    # ConflictChecker-ის დეტალურ შეტყობინებებს მოკლე და გასაგებ მიზეზებად აჯგუფებს
    def _classify_conflict(self, message):
        lowered_message = message.lower()
        if "is unavailable" in lowered_message:
            return "teacher_availability"
        if lowered_message.startswith("teacher ") and "already has a lecture" in lowered_message:
            return "teacher_timetable"
        if lowered_message.startswith("room ") and "already booked" in lowered_message:
            return "room_occupancy"
        if "also attends" in lowered_message:
            return "student_timetable"
        if "weekly session" in lowered_message or "weekly hours" in lowered_message:
            return "weekly_limit"
        if "already scheduled on" in lowered_message:
            return "daily_limit"
        return message

    # აღმოჩენილ დაბრკოლებებს ერთ მოქმედებით ახსნად წინადადებად აერთიანებს
    def _summarize_blockers(self, blockers):
        explanations = {
            "teacher_availability": "teacher unavailable periods",
            "teacher_timetable": "other lectures assigned to the teacher",
            "student_timetable": "overlapping lectures for enrolled students",
            "room_occupancy": "compatible rooms already occupied",
            "daily_limit": "the one-session-per-day rule",
            "weekly_limit": "the weekly session limit",
        }
        priority = (
            "teacher_availability",
            "teacher_timetable",
            "student_timetable",
            "room_occupancy",
            "daily_limit",
            "weekly_limit",
        )
        reasons = [explanations[key] for key in priority if key in blockers]
        reasons.extend(
            sorted(
                str(blocker)
                for blocker in blockers
                if blocker not in explanations
            )
        )
        if not reasons:
            return "no valid day, time, and compatible-room combination remains."
        return "all remaining options are blocked by " + "; ".join(reasons) + "."

    # შედეგების ცხრილისთვის საგნისა და ჯგუფის საერთო სახელს ქმნის
    def _display_name(self, subject_group):
        return f"{subject_group['name']} / {subject_group['group_code']}"
