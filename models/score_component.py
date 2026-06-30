# საგნის შეფასების კომპონენტის მონაცემთა მოდელი
class ScoreComponent:
    # ინახავს საგანს, დავალების ან გამოცდის სახელსა და მაქსიმალურ ქულას
    def __init__(self, component_id, subject_id, component_order, name, max_score):
        self._component_id = component_id
        self._subject_id = subject_id
        self._component_order = component_order
        self._name = name
        self._max_score = max_score

    @property
    def component_id(self):
        return self._component_id

    @property
    def subject_id(self):
        return self._subject_id

    @property
    def component_order(self):
        return self._component_order

    @property
    def name(self):
        return self._name

    @property
    def max_score(self):
        return self._max_score
