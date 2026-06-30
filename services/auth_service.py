# მოდულების იმპორტი
import sqlite3

from models.user import (
    Admin,
    SchedulerManager,
    StudentUser,
    TeacherUser,
    ViewerUser,
)
from database.database_manager import DatabaseManager
from services.notification_service import NotificationService
from security.passwords import (
    hash_password,
    password_policy_error,
    verify_password,
)

# აუტენტიფიკაციის კლასი, რეგისტრაცია/ლოგინი-სთვის
class AuthService:
    # ეს როლები რეგისტრაციის შემდეგ ადმინისტრატორის თანხმობას ელოდება
    APPROVAL_REQUIRED_ROLES = ("Scheduler Manager", "Teacher", "Student")
    OPEN_REGISTRATION_ROLE = "Viewer"

    # კონსტრუქტორი, რომელიც იღებს ბაზების დამუშავების კლასს
    def __init__(self, db_manager):
        self.db_manager = db_manager
        # ინახავს ხარვეზს რეგისტრაციის ან ლოგინის დროს
        self.last_error = ""
        self.last_requires_approval = False

    # დამთვალიერებელს მაშინვე ქმნის, სხვა საჯარო როლებს კი დასადასტურებლად ინახავს
    def register(
        self,
        username,
        password,
        role=OPEN_REGISTRATION_ROLE,
        full_name=None,
        email=None,
        phone=None,
        teacher_id=None,
    ):
        self.last_error = ""
        self.last_requires_approval = False

        if not self._validate_new_password(password):
            return False

        public_roles = (self.OPEN_REGISTRATION_ROLE,) + self.APPROVAL_REQUIRED_ROLES
        if role not in public_roles:
            self.last_error = "Invalid role selected."
            return False

        if role == "Teacher" and teacher_id is None:
            self.last_error = "Select the existing teacher profile for this account."
            return False
        if role == "Student" and (not full_name or not email):
            self.last_error = "Full name and email are required for this role."
            return False

        if role == self.OPEN_REGISTRATION_ROLE:
            return self._save_account(username, password, role)

        created = self._save_registration_request(
            username,
            password,
            role,
            full_name,
            email,
            phone,
            teacher_id,
        )
        self.last_requires_approval = created
        return created

    # რეგისტრაციის მოთხოვნას ჰეშირებული პაროლით ადმინისტრატორისთვის ინახავს
    def _save_registration_request(
        self,
        username,
        password,
        role,
        full_name,
        email,
        phone,
        teacher_id,
    ):
        conn = self.db_manager.connect()
        try:
            if conn.execute(
                "SELECT 1 FROM users WHERE username = ?",
                (username,),
            ).fetchone():
                self.last_error = "Username already exists."
                return False

            conn.execute(
                """
                INSERT INTO pending_registrations (
                    username,
                    password,
                    requested_role,
                    teacher_id,
                    full_name,
                    email,
                    phone
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    username,
                    hash_password(password),
                    role,
                    teacher_id,
                    full_name,
                    email,
                    phone,
                ),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError as error:
            conn.rollback()
            if "pending_registrations.username" in str(error):
                self.last_error = "A registration request already uses this username."
            elif "pending_registrations.email" in str(error):
                self.last_error = "A registration request already uses this email."
            else:
                self.last_error = "The submitted registration data is invalid."
            return False
        except ValueError as error:
            conn.rollback()
            self.last_error = str(error)
            return False
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not submit the registration request."
            return False
        finally:
            conn.close()

    # ავტორიზებულ ადმინისტრატორს ორივე ტიპის ანგარიშის შექმნის უფლებას აძლევს
    def create_account(
        self,
        username,
        password,
        role,
        requester,
        full_name=None,
        email=None,
        phone=None,
        teacher_id=None,
    ):
        self.last_error = ""
        if role not in DatabaseManager.ALLOWED_ROLES:
            self.last_error = "Invalid role selected."
            return False
        if not self._is_authenticated_admin(requester):
            self.last_error = "Only an authenticated Admin can create this account."
            return False
        if not self._validate_new_password(password):
            return False

        if role == "Teacher":
            if teacher_id is None:
                self.last_error = "Select an existing teacher profile."
                return False
            return self._save_linked_account(
                username,
                password,
                role,
                teacher_id=teacher_id,
            )
        if role == "Student":
            if not full_name or not email:
                self.last_error = "Student full name and email are required."
                return False
            return self._save_linked_account(
                username,
                password,
                role,
                full_name=full_name,
                email=email,
                phone=phone,
            )

        return self._save_account(username, password, role)

    # ადმინისტრატორის მიერ შექმნილ ანგარიშს შესაბამის პროფილთან ერთ ტრანზაქციაში აკავშირებს
    def _save_linked_account(
        self,
        username,
        password,
        role,
        full_name=None,
        email=None,
        phone=None,
        teacher_id=None,
    ):
        conn = self.db_manager.connect()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
                """,
                (username, hash_password(password), role),
            )
            user_id = cursor.lastrowid

            if role == "Teacher":
                cursor.execute(
                    """
                    INSERT INTO teacher_accounts (user_id, teacher_id)
                    VALUES (?, ?)
                    """,
                    (user_id, teacher_id),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO student_profiles (user_id, full_name, email, phone)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_id, full_name, email, phone),
                )

            conn.commit()
            return True
        except sqlite3.IntegrityError as error:
            conn.rollback()
            if "users.username" in str(error):
                self.last_error = "Username already exists."
            elif "teacher_accounts.teacher_id" in str(error):
                self.last_error = "This teacher already has a login account."
            elif "student_profiles.email" in str(error):
                self.last_error = "This student email already exists."
            else:
                self.last_error = "The submitted account data is invalid."
            return False
        except ValueError as error:
            conn.rollback()
            self.last_error = str(error)
            return False
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not create the linked account."
            return False
        finally:
            conn.close()

    # ადმინისტრატორის თანხმობის შემდეგ მოთხოვნიდან ქმნის შესაბამის ანგარიშსა და პროფილს
    def approve_registration(self, request_id, requester):
        self.last_error = ""
        if not self._is_authenticated_admin(requester):
            self.last_error = "Only an authenticated Admin can approve requests."
            return False

        conn = self.db_manager.connect()
        try:
            request = conn.execute(
                """
                SELECT username,
                       password,
                       requested_role,
                       teacher_id,
                       full_name,
                       email,
                       phone
                FROM pending_registrations
                WHERE id = ?
                """,
                (request_id,),
            ).fetchone()
            if request is None:
                self.last_error = "Registration request no longer exists."
                return False

            (
                username,
                password_hash,
                role,
                teacher_id,
                full_name,
                email,
                phone,
            ) = request
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
                """,
                (username, password_hash, role),
            )
            user_id = cursor.lastrowid

            if role == "Teacher":
                cursor.execute(
                    """
                    INSERT INTO teacher_accounts (user_id, teacher_id)
                    VALUES (?, ?)
                    """,
                    (user_id, teacher_id),
                )
            elif role == "Student":
                cursor.execute(
                    """
                    INSERT INTO student_profiles (user_id, full_name, email, phone)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_id, full_name, email, phone),
                )

            NotificationService(self.db_manager).send_to_user(
                requester.user_id,
                user_id,
                "Registration Approved",
                f"Your {role} account has been approved.",
                conn,
            )

            cursor.execute(
                "DELETE FROM pending_registrations WHERE id = ?",
                (request_id,),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError as error:
            conn.rollback()
            self.last_error = f"Could not approve this registration: {error}"
            return False
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not approve the registration request."
            return False
        finally:
            conn.close()

    # ადმინისტრატორს რეგისტრაციის მოთხოვნის უარყოფის უფლებას აძლევს
    def reject_registration(self, request_id, requester):
        self.last_error = ""
        if not self._is_authenticated_admin(requester):
            self.last_error = "Only an authenticated Admin can reject requests."
            return False

        conn = self.db_manager.connect()
        try:
            cursor = conn.execute(
                "DELETE FROM pending_registrations WHERE id = ?",
                (request_id,),
            )
            conn.commit()
            if cursor.rowcount == 0:
                self.last_error = "Registration request no longer exists."
                return False
            return True
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not reject the registration request."
            return False
        finally:
            conn.close()

    # ბაზაში ამოწმებს, რომ მოთხოვნის ავტორი მოქმედი ადმინისტრატორია
    def _is_authenticated_admin(self, requester):
        if not isinstance(requester, Admin) or requester.user_id is None:
            return False

        conn = self.db_manager.connect()
        try:
            row = conn.execute(
                """
                SELECT 1
                FROM users
                WHERE id = ? AND username = ? AND role = 'Admin'
                """,
                (requester.user_id, requester.username),
            ).fetchone()
            return row is not None
        finally:
            conn.close()

    # ახალი პაროლის სიგრძეს ერთიანი წესით ამოწმებს
    def _validate_new_password(self, password):
        self.last_error = password_policy_error(password)
        return not self.last_error

    # საერთო დამხმარე მეთოდი ანგარიშს ჰეშირებული პაროლით ინახავს
    def _save_account(self, username, password, role):
        # უკავშირდება ბაზას
        conn = self.db_manager.connect()

        # ქმნის ახალ მომხმარებლის ექაუნთს
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
            """, (username, hash_password(password), role))

            conn.commit()
            return True

        # მთლიანობის დარღვევისას განასხვავებს დუბლირებულ სახელს სხვა არასწორი მონაცემებისგან
        except sqlite3.IntegrityError as error:
            conn.rollback()
            if "users.username" in str(error):
                self.last_error = "Username already exists."
            else:
                self.last_error = "The submitted account data is invalid."
            return False
        except ValueError as error:
            conn.rollback()
            self.last_error = str(error)
            return False

        # მონაცემთა ბაზის სხვა შეცდომას ცალკე და სწორად აღწერს
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not create account because of a database error."
            return False

        # ვამთავრებთ კავშირს ბაზასთან
        finally:
            conn.close()

    # მეთოდი უკვე არსებული მომხმარებლის ექაუნთზე შესასვლელად
    # მომხმარებელს საკუთარი ანგარიშის პაროლის შეცვლას აძლევს
    def change_password(self, user, current_password, new_password):
        self.last_error = ""
        if user is None or user.user_id is None:
            self.last_error = "Current account could not be identified."
            return False
        if not current_password or not new_password:
            self.last_error = "Current password and new password are required."
            return False
        if not self._validate_new_password(new_password):
            return False
        if current_password == new_password:
            self.last_error = "New password must be different from the current password."
            return False

        conn = self.db_manager.connect()
        try:
            row = conn.execute(
                """
                SELECT password
                FROM users
                WHERE id = ? AND username = ?
                """,
                (user.user_id, user.username),
            ).fetchone()
            if row is None:
                self.last_error = "Current account no longer exists."
                return False
            if not verify_password(current_password, row[0]):
                self.last_error = "Current password is incorrect."
                return False

            conn.execute(
                """
                UPDATE users
                SET password = ?
                WHERE id = ?
                """,
                (hash_password(new_password), user.user_id),
            )
            conn.commit()
            return True
        except ValueError as error:
            conn.rollback()
            self.last_error = str(error)
            return False
        except sqlite3.Error:
            conn.rollback()
            self.last_error = "Could not change password because of a database error."
            return False
        finally:
            conn.close()

    def login(self, username, password):
        conn = self.db_manager.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, password, role
                FROM users
                WHERE username = ?
            """, (username,))

            # ამოწმებს შეყვანილ მონაცემებს
            user_data = cursor.fetchone()
        finally:
            conn.close()

        if user_data is None:
            return None

        user_id, username, stored_password, role = user_data
        if not verify_password(password, stored_password):
            return None

        # როლის მიხედვით შეიყვანს აპლიკაციაში და მისცემს შესაბამის უფლებებს
        if role == "Admin":
            return Admin(user_id, username, role)
        elif role == "Scheduler Manager":
            return SchedulerManager(user_id, username, role)
        elif role == "Teacher":
            return TeacherUser(user_id, username, role)
        elif role == "Student":
            return StudentUser(user_id, username, role)
        elif role == "Viewer":
            return ViewerUser(user_id, username, role)

        return None
