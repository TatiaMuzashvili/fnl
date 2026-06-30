import sqlite3
from collections import OrderedDict


# საგნის ჯგუფებისთვის მასწავლებლების ავტომატურად მიბმის სერვისი
class TeacherAssignmentService:
    # ინახავს ბაზასთან სამუშაო ობიექტს
    def __init__(self, db_manager):
        self.db_manager = db_manager

    # ჯგუფის კოდიდან იღებს კლასტერის პირველ ნაწილს, მაგალითად 1.1 -> 1
    def cluster_prefix(self, group_code):
        return str(group_code).split(".", 1)[0].strip()

    # თითო საგნის თითო კლასტერს ერთ თავისუფალ მასწავლებელს აბარებს
    def auto_assign_subject_group_teachers(self):
        conn = self.db_manager.connect()
        try:
            groups = conn.execute("""
                SELECT subject_groups.id,
                       subject_groups.subject_id,
                       subjects.name,
                       subject_groups.group_code,
                       subject_groups.teacher_id
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                WHERE subject_groups.is_active = 1
                ORDER BY subjects.id ASC,
                         subject_groups.group_code ASC,
                         subject_groups.id ASC
            """).fetchall()
            teachers = conn.execute(
                "SELECT id, full_name FROM teachers ORDER BY id ASC"
            ).fetchall()

            if not groups:
                raise ValueError("No active subject groups are available.")
            if not teachers:
                raise ValueError("No teachers are available.")

            clusters = OrderedDict()
            cluster_teachers = {}
            teacher_clusters = {}

            for group_id, subject_id, subject_name, group_code, teacher_id in groups:
                cluster_key = (
                    subject_id,
                    subject_name,
                    self.cluster_prefix(group_code),
                )
                clusters.setdefault(cluster_key, []).append(
                    {
                        "group_id": group_id,
                        "group_code": group_code,
                        "teacher_id": teacher_id,
                    }
                )

                if teacher_id is None:
                    continue

                existing_cluster_teacher = cluster_teachers.get(cluster_key)
                if (
                    existing_cluster_teacher is not None
                    and existing_cluster_teacher != teacher_id
                ):
                    raise ValueError(
                        f"{subject_name} cluster {cluster_key[2]} already has "
                        "more than one teacher."
                    )
                cluster_teachers[cluster_key] = teacher_id

                existing_teacher_cluster = teacher_clusters.get(teacher_id)
                if (
                    existing_teacher_cluster is not None
                    and existing_teacher_cluster != cluster_key
                ):
                    raise ValueError(
                        "A teacher is already assigned to more than one "
                        "subject group cluster."
                    )
                teacher_clusters[teacher_id] = cluster_key

            available_teacher_ids = [
                teacher_id
                for teacher_id, _teacher_name in teachers
                if teacher_id not in teacher_clusters
            ]
            required_new_teachers = sum(
                1 for cluster_key in clusters
                if cluster_key not in cluster_teachers
            )
            if len(available_teacher_ids) < required_new_teachers:
                raise ValueError(
                    "Not enough free teachers. "
                    f"Need {required_new_teachers}, available {len(available_teacher_ids)}."
                )

            updated_groups = 0
            assigned_clusters = 0
            teacher_index = 0
            for cluster_key, cluster_groups in clusters.items():
                teacher_id = cluster_teachers.get(cluster_key)
                if teacher_id is None:
                    teacher_id = available_teacher_ids[teacher_index]
                    teacher_index += 1
                    assigned_clusters += 1

                for group in cluster_groups:
                    if group["teacher_id"] == teacher_id:
                        continue
                    conn.execute(
                        """
                        UPDATE subject_groups
                        SET teacher_id = ?
                        WHERE id = ?
                        """,
                        (teacher_id, group["group_id"]),
                    )
                    updated_groups += 1

            conn.commit()
            return {
                "assigned_clusters": assigned_clusters,
                "total_clusters": len(clusters),
                "updated_groups": updated_groups,
            }
        except (sqlite3.Error, ValueError):
            conn.rollback()
            raise
        finally:
            conn.close()
