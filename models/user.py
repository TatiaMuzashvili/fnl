# მომხმარებლის კლასი
class User:
    # კონსტრუქტორი აიდის, სახელისა და როლისთვის
    def __init__(self, user_id, username, role):
        self._user_id = user_id
        self._username = username
        self._role = role

    @property
    def user_id(self):
        return self._user_id

    @property
    def username(self):
        return self._username

    @property
    def role(self):
        return self._role

    # ზოგადი უფლებები აბსტრაქციისთვის
    def can_manage_data(self):
        return False

    def can_generate_timetable(self):
        return False

    def can_view_own_lectures(self):
        return False

    def can_view_public_schedule(self):
        return False

    def can_export_timetable_pdf(self):
        return False

    def can_view_statistics(self):
        return False

    def can_view_scores(self):
        return False

    def can_grade_students(self):
        return False


# ადმინის კლასი
class Admin(User):
    # უფლებები
    def can_manage_data(self):
        return True

    def can_generate_timetable(self):
        return True

    def can_export_timetable_pdf(self):
        return True

    def can_view_statistics(self):
        return True


# მენეჯერის კლასი
class SchedulerManager(User):
    # უფლებები
    def can_manage_data(self):
        return False

    def can_generate_timetable(self):
        return True

    def can_export_timetable_pdf(self):
        return True

    def can_view_statistics(self):
        return True


# მასწავლებლის ანგარიშის კლასი
class TeacherUser(User):
    # მასწავლებელი მხოლოდ საკუთარ ლექციებს ნახავს
    def can_view_own_lectures(self):
        return True

    def can_view_scores(self):
        return True

    def can_grade_students(self):
        return True


# სტუდენტის ანგარიშის კლასი
class StudentUser(User):
    # სტუდენტი მხოლოდ მის საგნებზე ჩანიშნულ ლექციებს ნახავს
    def can_view_own_lectures(self):
        return True

    def can_view_scores(self):
        return True


# თავისუფლად რეგისტრირებული დამთვალიერებლის კლასი
class ViewerUser(User):
    # დამთვალიერებელი მხოლოდ საჯარო განრიგსა და სახელებს ხედავს
    def can_view_public_schedule(self):
        return True

    def can_export_timetable_pdf(self):
        return True

    def can_view_statistics(self):
        return True
