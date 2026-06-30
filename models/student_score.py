# სტუდენტის ერთი შეფასების მონაცემთა მოდელი
class StudentScore:
    # ინახავს სტუდენტს, შეფასების კომპონენტს, ქულასა და შემფასებელ მასწავლებელს
    def __init__(
        self,
        user_id,
        score_component_id,
        score,
        graded_by_teacher_id,
        updated_at=None,
    ):
        self._user_id = user_id
        self._score_component_id = score_component_id
        self._score = score
        self._graded_by_teacher_id = graded_by_teacher_id
        self._updated_at = updated_at

    @property
    def user_id(self):
        return self._user_id

    @property
    def score_component_id(self):
        return self._score_component_id

    @property
    def score(self):
        return self._score

    @property
    def graded_by_teacher_id(self):
        return self._graded_by_teacher_id

    @property
    def updated_at(self):
        return self._updated_at
