from services.notification_service import NotificationService


# საბოლოო ქულისა და შეფასების გეგმის მდგომარეობის სერვისი
class GradingService:
    # კონსტრუქტორი ბაზასთან სამუშაო კლასს ინახავს
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # საგნისთვის კონფიგურირებული მაქსიმალური ქულების ჯამს აბრუნებს
    def get_plan_total(self, subject_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            total = conn.execute(
                """
                SELECT COALESCE(SUM(max_score), 0)
                FROM subject_score_components
                WHERE subject_id = ?
                """,
                (subject_id,),
            ).fetchone()[0]
            return float(total)
        finally:
            if owns_connection:
                conn.close()

    # ამოწმებს, მზად არის თუ არა საგანი საბოლოო ქულისთვის ან გამოქვეყნებისთვის
    def ensure_plan_complete(self, subject_id, connection=None):
        configured_total = self.get_plan_total(subject_id, connection)
        if abs(configured_total - 100.0) > 0.0001:
            raise ValueError(
                f"Grading plan incomplete: {self._format_score(configured_total)}/100 configured."
            )
        return True

    # საგნის ჯგუფის მიხედვით სტუდენტის საბოლოო ქულის სტატუსს აბრუნებს
    def get_group_grade_summary(self, student_user_id, subject_group_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            subject_row = conn.execute(
                """
                SELECT subject_id
                FROM subject_groups
                WHERE id = ?
                """,
                (subject_group_id,),
            ).fetchone()
            if subject_row is None:
                return self._build_grade_summary([], 0.0, 0.0)
            summary = self.get_grade_summary(student_user_id, subject_row[0], conn)
            self._attach_publication_status(
                summary,
                student_user_id,
                subject_group_id,
                conn,
            )
            return summary
        finally:
            if owns_connection:
                conn.close()

    # სტუდენტის ქულების მიხედვით UI-სთვის საჭირო სტატუსსა და ტექსტებს ამზადებს
    def get_grade_summary(self, student_user_id, subject_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT subject_score_components.max_score,
                       student_scores.score
                FROM subject_score_components
                LEFT JOIN student_scores
                  ON student_scores.score_component_id = subject_score_components.id
                 AND student_scores.user_id = ?
                WHERE subject_score_components.subject_id = ?
                ORDER BY subject_score_components.component_order ASC,
                         subject_score_components.id ASC
                """,
                (student_user_id, subject_id),
            ).fetchall()
            configured_total = sum(float(row[0]) for row in rows)
            earned_total = sum(float(row[1]) for row in rows if row[1] is not None)
            return self._build_grade_summary(rows, configured_total, earned_total)
        finally:
            if owns_connection:
                conn.close()

    # საბოლოო ქულას მხოლოდ დასრულებული გეგმისა და ყველა შეტანილი შეფასებისას ითვლის
    def calculate_final_grade(self, student_user_id, subject_id, connection=None):
        summary = self.get_grade_summary(student_user_id, subject_id, connection)
        if not summary["final_available"]:
            raise ValueError(summary["status_message"])
        return summary["earned_total"]

    # მასწავლებელი საბოლოო ქულას აქვეყნებს, თუ გეგმა დასრულებულია და ყველა ქულა შეტანილია
    def publish_final_grade(
        self,
        student_user_id,
        subject_group_id,
        teacher_user_id,
        connection=None,
    ):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            group_row = conn.execute(
                """
                SELECT subject_groups.subject_id,
                       subject_groups.teacher_id,
                       subjects.name,
                       subject_groups.group_code
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = subject_groups.teacher_id
                WHERE subject_groups.id = ?
                  AND teacher_accounts.user_id = ?
                """,
                (subject_group_id, teacher_user_id),
            ).fetchone()
            if group_row is None:
                raise ValueError("You are not assigned to teach this subject group.")
            subject_id, teacher_id, subject_name, group_code = group_row

            enrollment = conn.execute(
                """
                SELECT 1
                FROM student_subject_group_enrollments
                WHERE user_id = ?
                  AND subject_group_id = ?
                """,
                (student_user_id, subject_group_id),
            ).fetchone()
            if enrollment is None:
                raise ValueError("Selected student is not enrolled in this subject group.")

            summary = self.get_grade_summary(student_user_id, subject_id, conn)
            if not summary["final_available"]:
                raise ValueError(summary["status_message"])

            final_score = round(float(summary["earned_total"]), 1)
            existing_publication = conn.execute(
                """
                SELECT final_score
                FROM final_grade_publications
                WHERE student_user_id = ?
                  AND subject_group_id = ?
                """,
                (student_user_id, subject_group_id),
            ).fetchone()
            should_notify_student = (
                existing_publication is None
                or abs(float(existing_publication[0]) - final_score) > 0.0001
            )
            conn.execute(
                """
                INSERT INTO final_grade_publications (
                    student_user_id,
                    subject_group_id,
                    final_score,
                    published_by_teacher_id,
                    published_at
                )
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_user_id, subject_group_id) DO UPDATE SET
                    final_score = excluded.final_score,
                    published_by_teacher_id = excluded.published_by_teacher_id,
                    published_at = CURRENT_TIMESTAMP
                """,
                (
                    student_user_id,
                    subject_group_id,
                    final_score,
                    teacher_id,
                ),
            )
            if should_notify_student:
                NotificationService(self.db_manager).send_to_user(
                    teacher_user_id,
                    student_user_id,
                    "Final Grade Published",
                    (
                        f"Your final grade for {subject_name} / {group_code} "
                        f"has been published: {self._format_score(final_score)} / 100."
                    ),
                    conn,
                )
            if owns_connection:
                conn.commit()
            summary = self.get_group_grade_summary(
                student_user_id,
                subject_group_id,
                conn,
            )
            return summary
        except Exception:
            if owns_connection:
                conn.rollback()
            raise
        finally:
            if owns_connection:
                conn.close()

    # საბოლოო ქულის ხელმისაწვდომობას ერთ ადგილზე წყვეტს
    def _build_grade_summary(self, rows, configured_total, earned_total):
        component_count = len(rows)
        ungraded_count = sum(1 for row in rows if row[1] is None)
        if component_count == 0:
            return {
                "configured_total": configured_total,
                "earned_total": earned_total,
                "ungraded_count": ungraded_count,
                "final_available": False,
                "total_label": "Provisional score: 0 points",
                "status_message": (
                    "Grading plan incomplete: 0/100 configured. "
                    "Final grade is unavailable."
                ),
            }
        if abs(configured_total - 100.0) > 0.0001:
            return {
                "configured_total": configured_total,
                "earned_total": earned_total,
                "ungraded_count": ungraded_count,
                "final_available": False,
                "total_label": (
                    f"Provisional score: {self._format_score(earned_total)} points"
                ),
                "status_message": (
                    "Grading plan incomplete: "
                    f"{self._format_score(configured_total)}/100 configured. "
                    "Final grade is unavailable."
                ),
            }
        if ungraded_count:
            return {
                "configured_total": configured_total,
                "earned_total": earned_total,
                "ungraded_count": ungraded_count,
                "final_available": False,
                "total_label": (
                    f"Provisional score: {self._format_score(earned_total)} / 100"
                ),
                "status_message": (
                    f"Final grade unavailable: {ungraded_count} component(s) are ungraded."
                ),
            }
        return {
            "configured_total": configured_total,
            "earned_total": earned_total,
            "ungraded_count": ungraded_count,
            "final_available": True,
            "total_label": f"Final grade: {self._format_score(earned_total)} / 100",
            "status_message": "Grading plan complete: 100/100 configured.",
        }

    # გამოქვეყნებული ქულის მდგომარეობას მიმდინარე დათვლილ ქულას ადარებს
    def _attach_publication_status(
        self,
        summary,
        student_user_id,
        subject_group_id,
        connection,
    ):
        publication = connection.execute(
            """
            SELECT final_score, published_at
            FROM final_grade_publications
            WHERE student_user_id = ?
              AND subject_group_id = ?
            """,
            (student_user_id, subject_group_id),
        ).fetchone()
        summary["published"] = publication is not None
        summary["published_current"] = False
        summary["published_score"] = None
        summary["published_at"] = None
        summary["publication_message"] = "Final grade is not published yet."
        if publication is None:
            return

        published_score = float(publication[0])
        summary["published_score"] = published_score
        summary["published_at"] = publication[1]
        if not summary["final_available"]:
            summary["publication_message"] = (
                "Published grade exists, but the current grading plan is not complete."
            )
            return

        summary["published_current"] = (
            abs(published_score - float(summary["earned_total"])) < 0.0001
        )
        if summary["published_current"]:
            summary["publication_message"] = (
                "Published final grade: "
                f"{self._format_score(published_score)} / 100"
                f" ({publication[1]})."
            )
        else:
            summary["publication_message"] = (
                "Published final grade needs republishing: "
                f"{self._format_score(published_score)} / 100 published, "
                f"current final is {self._format_score(summary['earned_total'])} / 100."
            )

    # ქულას ზედმეტი ათწილადი ნულების გარეშე აჩვენებს
    def _format_score(self, value):
        return f"{float(value):.1f}".rstrip("0").rstrip(".")
