# ქულის ხელით გადასამოწმებელი გაფრთხილების მონაცემთა მოდელი
class ScoreAlert:
    # ინახავს სტუდენტს, ქულის ჩანაწერს, ნორმალიზებულ ცვლილებასა და სტატუსს
    def __init__(
        self,
        alert_id,
        student_user_id,
        score_component_id,
        previous_average_percent,
        new_score_percent,
        improvement_percent,
        status="Pending",
    ):
        self._alert_id = alert_id
        self._student_user_id = student_user_id
        self._score_component_id = score_component_id
        self._previous_average_percent = previous_average_percent
        self._new_score_percent = new_score_percent
        self._improvement_percent = improvement_percent
        self._status = status

    @property
    def alert_id(self):
        return self._alert_id

    @property
    def student_user_id(self):
        return self._student_user_id

    @property
    def score_component_id(self):
        return self._score_component_id

    @property
    def previous_average_percent(self):
        return self._previous_average_percent

    @property
    def new_score_percent(self):
        return self._new_score_percent

    @property
    def improvement_percent(self):
        return self._improvement_percent

    @property
    def status(self):
        return self._status
