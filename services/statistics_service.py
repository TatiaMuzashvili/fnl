# სტატისტიკის კლასი
from database.database_manager import TIMETABLE_DAYS, TIMETABLE_LECTURE_BLOCKS

# დაბალი/მაღალი შედეგი მხოლოდ რამდენიმე შეფასების შემდეგ გამოჩნდება
MIN_EXTREME_GRADED_COMPONENTS = 3


class StatisticsService:
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # მეთოდი იღებს შესაბამის სტატისტიკებს
    def get_counts(self):
        conn = self.db_manager.connect()
        try:
            cursor = conn.cursor()
            return self._get_counts(cursor)
        finally:
            conn.close()

    # ადმინის ანალიტიკისთვის ყველა მაჩვენებელს ერთიანად აბრუნებს
    def get_admin_analytics(self):
        conn = self.db_manager.connect()
        try:
            cursor = conn.cursor()
            return {
                "counts": self._get_counts(cursor),
                "score_alerts": self.get_score_alert_summary(cursor),
                "average_scores": self.get_average_scores_by_subject(cursor),
                "student_extremes": self.get_student_score_extremes(cursor),
                "teacher_workload": self.get_teacher_workload(cursor),
                "room_utilization": self.get_room_utilization(cursor),
                "schedule_completion": self.get_schedule_completion(cursor),
                "lock_summary": self.get_lock_summary(cursor),
            }
        finally:
            conn.close()

    # Pending გაფრთხილებებსა და სტატუსების რაოდენობას ითვლის
    def get_score_alert_summary(self, cursor):
        pending_count = cursor.execute(
            "SELECT COUNT(*) FROM score_alerts WHERE status = 'Pending'"
        ).fetchone()[0]
        status_rows = cursor.execute(
            """
            SELECT status, COUNT(*)
            FROM score_alerts
            GROUP BY status
            ORDER BY status ASC
            """
        ).fetchall()
        return {
            "pending": pending_count,
            "statuses": status_rows,
        }

    # საგნების მიხედვით შეყვანილი ქულების საშუალო პროცენტს ითვლის
    def get_average_scores_by_subject(self, cursor):
        return cursor.execute(
            """
            SELECT subjects.name,
                   ROUND(
                       SUM(student_scores.score) * 100.0
                       / SUM(subject_score_components.max_score),
                       1
                   ) AS average_percent,
                   COUNT(student_scores.score_component_id) AS graded_entries
            FROM student_scores
            JOIN subject_score_components
              ON subject_score_components.id = student_scores.score_component_id
            JOIN subjects ON subjects.id = subject_score_components.subject_id
            GROUP BY subjects.id, subjects.name
            ORDER BY subjects.id ASC
            """
        ).fetchall()

    # ძალიან დაბალი ან ძალიან მაღალი საშუალო შედეგის მქონე სტუდენტებს აბრუნებს
    def get_student_score_extremes(self, cursor):
        return cursor.execute(
            """
            SELECT full_name,
                   subject_name,
                   average_percent,
                   graded_entries,
                   CASE
                       WHEN average_percent <= 50 THEN 'Low'
                       ELSE 'High'
                   END AS category
            FROM (
                SELECT student_profiles.full_name AS full_name,
                       subjects.name AS subject_name,
                       ROUND(
                           SUM(student_scores.score) * 100.0
                           / SUM(subject_score_components.max_score),
                           1
                       ) AS average_percent,
                       COUNT(student_scores.score_component_id) AS graded_entries
                FROM student_scores
                JOIN student_profiles
                  ON student_profiles.user_id = student_scores.user_id
                JOIN subject_score_components
                  ON subject_score_components.id = student_scores.score_component_id
                JOIN subjects ON subjects.id = subject_score_components.subject_id
                GROUP BY student_profiles.user_id,
                         student_profiles.full_name,
                         subjects.id,
                         subjects.name
            )
            WHERE graded_entries >= ?
              AND (average_percent <= 50 OR average_percent >= 90)
            ORDER BY CASE WHEN average_percent <= 50 THEN 0 ELSE 1 END ASC,
                     CASE
                         WHEN average_percent <= 50 THEN average_percent
                         ELSE -average_percent
                     END ASC,
                     full_name ASC
            LIMIT 12
            """,
            (MIN_EXTREME_GRADED_COMPONENTS,),
        ).fetchall()

    # მასწავლებლის დატვირთვას აქტიური ჯგუფებისა და განრიგის სესიების მიხედვით ითვლის
    def get_teacher_workload(self, cursor):
        return cursor.execute(
            """
            SELECT teachers.full_name,
                   COUNT(DISTINCT subject_groups.id) AS active_groups,
                   COUNT(timetable.id) AS scheduled_sessions,
                   COUNT(timetable.id) * 2 AS weekly_hours
            FROM teachers
            LEFT JOIN subject_groups
              ON subject_groups.teacher_id = teachers.id
             AND subject_groups.is_active = 1
            LEFT JOIN timetable
              ON timetable.subject_group_id = subject_groups.id
            GROUP BY teachers.id, teachers.full_name
            ORDER BY scheduled_sessions DESC,
                     active_groups DESC,
                     teachers.id ASC
            LIMIT 12
            """
        ).fetchall()

    # ოთახების გამოყენებას კვირის შესაძლო ბლოკების მიხედვით პროცენტულად ითვლის
    def get_room_utilization(self, cursor):
        weekly_blocks = len(TIMETABLE_DAYS) * len(TIMETABLE_LECTURE_BLOCKS)
        return cursor.execute(
            """
            SELECT rooms.room_number,
                   buildings.name,
                   rooms.room_type,
                   COUNT(timetable.id) AS scheduled_sessions,
                   ROUND(COUNT(timetable.id) * 100.0 / ?, 1) AS utilization_percent
            FROM rooms
            JOIN buildings ON buildings.id = rooms.building_id
            LEFT JOIN timetable ON timetable.room_id = rooms.id
            GROUP BY rooms.id,
                     rooms.room_number,
                     buildings.name,
                     rooms.room_type
            ORDER BY scheduled_sessions DESC,
                     rooms.id ASC
            LIMIT 12
            """,
            (weekly_blocks,),
        ).fetchall()

    # აქტიური ჯგუფების საჭირო სესიებს არსებულ განრიგს ადარებს
    def get_schedule_completion(self, cursor):
        expected_sessions = cursor.execute(
            """
            SELECT COALESCE(SUM(subjects.hours_per_week / 2), 0)
            FROM subject_groups
            JOIN subjects ON subjects.id = subject_groups.subject_id
            WHERE subject_groups.is_active = 1
            """
        ).fetchone()[0]
        scheduled_sessions = cursor.execute(
            """
            SELECT COUNT(*)
            FROM timetable
            JOIN subject_groups
              ON subject_groups.id = timetable.subject_group_id
            WHERE subject_groups.is_active = 1
            """
        ).fetchone()[0]
        expected_sessions = int(expected_sessions or 0)
        scheduled_sessions = int(scheduled_sessions or 0)
        return {
            "expected": expected_sessions,
            "scheduled": scheduled_sessions,
            "unscheduled": max(expected_sessions - scheduled_sessions, 0),
            "extra": max(scheduled_sessions - expected_sessions, 0),
        }

    # ჩაკეტილი და თავისუფალი ლექციების რაოდენობას აბრუნებს
    def get_lock_summary(self, cursor):
        locked = cursor.execute(
            "SELECT COUNT(*) FROM timetable WHERE is_locked = 1"
        ).fetchone()[0]
        unlocked = cursor.execute(
            "SELECT COUNT(*) FROM timetable WHERE is_locked = 0"
        ).fetchone()[0]
        return {
            "locked": locked,
            "unlocked": unlocked,
            "total": locked + unlocked,
        }

    # ძირითადი ცხრილების ჩანაწერების რაოდენობას აჯამებს
    def _get_counts(self, cursor):
        return {
            "teachers": self._count(cursor, "teachers"),
            "subject_groups": self._count(cursor, "subject_groups"),
            "buildings": self._count(cursor, "buildings"),
            "rooms": self._count(cursor, "rooms"),
            "subjects": self._count(cursor, "subjects"),
            "timetable": self._count(cursor, "timetable")
        }

    # დამხმარე მეთოდი ჩანაწერის წამოსაღებად
    def _count(self, cursor, table_name):
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        return cursor.fetchone()[0]
