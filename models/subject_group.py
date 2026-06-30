# საგნის ჯგუფის მონაცემთა მოდელი
class SubjectGroup:
    # ინახავს საგანს, ჯგუფის კოდს, მასწავლებელსა და სტუდენტების ზღვარს
    def __init__(
        self,
        subject_group_id,
        subject_id,
        group_code,
        teacher_id,
        max_students,
    ):
        self._subject_group_id = subject_group_id
        self._subject_id = subject_id
        self._group_code = group_code
        self._teacher_id = teacher_id
        self._max_students = max_students

    @property
    def subject_group_id(self):
        return self._subject_group_id

    @property
    def subject_id(self):
        return self._subject_id

    @property
    def group_code(self):
        return self._group_code

    @property
    def teacher_id(self):
        return self._teacher_id

    @property
    def max_students(self):
        return self._max_students
