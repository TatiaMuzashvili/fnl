from services.notification_service import NotificationService


# ქულების უჩვეულო ცვლილებების შემოწმების სერვისი
class ScoreAnomalyService:
    MINIMUM_PREVIOUS_SCORES = 4
    MAXIMUM_PREVIOUS_AVERAGE = 50.0
    MINIMUM_NEW_SCORE = 90.0
    MINIMUM_IMPROVEMENT = 40.0

    # კონსტრუქტორი ბაზასთან სამუშაო კლასს ინახავს
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # სტუდენტის ერთი საგნის ყველა შეტანილ ქულას ხელახლა ამოწმებს
    def check_subject_scores(self, student_user_id, subject_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT student_scores.score_component_id
                FROM student_scores
                JOIN subject_score_components
                  ON subject_score_components.id = student_scores.score_component_id
                WHERE student_scores.user_id = ?
                  AND subject_score_components.subject_id = ?
                ORDER BY subject_score_components.component_order ASC,
                         subject_score_components.id ASC
                """,
                (student_user_id, subject_id),
            ).fetchall()
            results = []
            for row in rows:
                result = self.check_score(
                    student_user_id,
                    row[0],
                    connection=conn,
                )
                if result is not None:
                    results.append(result)
            if owns_connection:
                conn.commit()
            return results
        finally:
            if owns_connection:
                conn.close()

    # საგნის ყველა სტუდენტს თავიდან უმოწმებს, ვისაც უკვე აქვს ქულა შეტანილი
    def check_all_subject_scores(self, subject_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT student_scores.user_id
                FROM student_scores
                JOIN subject_score_components
                  ON subject_score_components.id = student_scores.score_component_id
                WHERE subject_score_components.subject_id = ?
                ORDER BY student_scores.user_id ASC
                """,
                (subject_id,),
            ).fetchall()
            results = []
            for row in rows:
                results.extend(
                    self.check_subject_scores(
                        row[0],
                        subject_id,
                        connection=conn,
                    )
                )
            if owns_connection:
                conn.commit()
            return results
        finally:
            if owns_connection:
                conn.close()

    # ახალ ან განახლებულ ქულას იმავე საგნის წინა ნორმალიზებულ ქულებს ადარებს
    def check_score(self, student_user_id, score_component_id, connection=None):
        owns_connection = connection is None
        conn = connection or self.db_manager.connect()
        try:
            current_score = conn.execute(
                """
                SELECT student_scores.score,
                       subject_score_components.max_score,
                       subject_score_components.subject_id,
                       subject_score_components.component_order,
                       subject_score_components.id,
                       student_scores.graded_by_teacher_id
                FROM student_scores
                JOIN subject_score_components
                  ON subject_score_components.id = student_scores.score_component_id
                WHERE student_scores.user_id = ?
                  AND student_scores.score_component_id = ?
                """,
                (student_user_id, score_component_id),
            ).fetchone()
            if current_score is None:
                return None

            (
                score,
                maximum,
                subject_id,
                current_order,
                current_component_id,
                graded_by_teacher_id,
            ) = current_score
            previous_scores = conn.execute(
                """
                SELECT student_scores.score,
                       subject_score_components.max_score
                FROM student_scores
                JOIN subject_score_components
                  ON subject_score_components.id = student_scores.score_component_id
                WHERE student_scores.user_id = ?
                  AND subject_score_components.subject_id = ?
                  AND (
                      subject_score_components.component_order < ?
                      OR (
                          subject_score_components.component_order = ?
                          AND subject_score_components.id < ?
                      )
                  )
                ORDER BY subject_score_components.component_order ASC,
                         subject_score_components.id ASC
                """,
                (
                    student_user_id,
                    subject_id,
                    current_order,
                    current_order,
                    current_component_id,
                ),
            ).fetchall()
            if len(previous_scores) < self.MINIMUM_PREVIOUS_SCORES:
                return self._remove_alert(
                    conn,
                    student_user_id,
                    score_component_id,
                    owns_connection,
                )

            normalized_previous_scores = [
                float(previous_score) / float(previous_maximum) * 100.0
                for previous_score, previous_maximum in previous_scores
            ]
            previous_average = sum(normalized_previous_scores) / len(
                normalized_previous_scores
            )
            new_score_percent = float(score) / float(maximum) * 100.0
            improvement = new_score_percent - previous_average

            if not (
                previous_average <= self.MAXIMUM_PREVIOUS_AVERAGE
                and new_score_percent >= self.MINIMUM_NEW_SCORE
                and improvement >= self.MINIMUM_IMPROVEMENT
            ):
                return self._remove_alert(
                    conn,
                    student_user_id,
                    score_component_id,
                    owns_connection,
                )

            existing_alert = conn.execute(
                """
                SELECT id,
                       status,
                       previous_average_percent,
                       new_score_percent,
                       improvement_percent
                FROM score_alerts
                WHERE student_user_id = ? AND score_component_id = ?
                """,
                (student_user_id, score_component_id),
            ).fetchone()
            alert_changed = existing_alert is None or any(
                abs(float(saved_value) - float(new_value)) > 0.0001
                for saved_value, new_value in (
                    (existing_alert[2], previous_average),
                    (existing_alert[3], new_score_percent),
                    (existing_alert[4], improvement),
                )
            )

            conn.execute(
                """
                INSERT INTO score_alerts (
                    student_user_id,
                    score_component_id,
                    previous_average_percent,
                    new_score_percent,
                    improvement_percent
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(student_user_id, score_component_id) DO UPDATE SET
                    previous_average_percent = excluded.previous_average_percent,
                    new_score_percent = excluded.new_score_percent,
                    improvement_percent = excluded.improvement_percent,
                    status = CASE
                        WHEN ? THEN 'Pending'
                        ELSE score_alerts.status
                    END,
                    reviewed_at = CASE
                        WHEN ? THEN NULL
                        ELSE score_alerts.reviewed_at
                    END,
                    reviewed_by_user_id = CASE
                        WHEN ? THEN NULL
                        ELSE score_alerts.reviewed_by_user_id
                    END
                """,
                (
                    student_user_id,
                    score_component_id,
                    previous_average,
                    new_score_percent,
                    improvement,
                    alert_changed,
                    alert_changed,
                    alert_changed,
                ),
            )
            if existing_alert is None or (
                existing_alert[1] != "Pending" and alert_changed
            ):
                self._notify_admins(
                    conn,
                    graded_by_teacher_id,
                    previous_average,
                    new_score_percent,
                )
            if owns_connection:
                conn.commit()
            return {
                "created": existing_alert is None,
                "updated": existing_alert is not None,
                "reopened": existing_alert is not None
                and existing_alert[1] != "Pending"
                and alert_changed,
                "previous_average_percent": previous_average,
                "new_score_percent": new_score_percent,
                "improvement_percent": improvement,
            }
        finally:
            if owns_connection:
                conn.close()

    # ქულა აღარ არის უჩვეულო თუ გახდა, ძველ გაფრთხილებას მთლიანად შლის
    def _remove_alert(
        self,
        connection,
        student_user_id,
        score_component_id,
        owns_connection,
    ):
        cursor = connection.execute(
            """
            DELETE FROM score_alerts
            WHERE student_user_id = ?
              AND score_component_id = ?
            """,
            (student_user_id, score_component_id),
        )
        if owns_connection:
            connection.commit()
        if cursor.rowcount == 0:
            return None
        return {"removed": True}

    # ახალი ან ხელახლა გახსნილი გაფრთხილების შესახებ ადმინისტრატორებს ატყობინებს
    def _notify_admins(
        self,
        connection,
        teacher_id,
        previous_average,
        new_score,
    ):
        sender_row = connection.execute(
            """
            SELECT user_id
            FROM teacher_accounts
            WHERE teacher_id = ?
            """,
            (teacher_id,),
        ).fetchone()
        if sender_row is None:
            return 0

        message = (
            "New score inconsistency requires review.\n\n"
            f"{self.format_alert_message(previous_average, new_score)}"
        )
        return NotificationService(self.db_manager).send_to_admins(
            sender_row[0],
            "New score inconsistency requires review.",
            message,
            connection,
        )

    # ადმინისტრატორისთვის ნეიტრალურ ხელით გადასამოწმებელ ტექსტს ქმნის
    def format_alert_message(self, previous_average, new_score):
        return (
            "Unusual score change detected.\n"
            f"Previous average: {round(float(previous_average))}%\n"
            f"New score: {round(float(new_score))}%\n"
            "Requires manual review."
        )
