# საგნის მონაცემთა მოდელი
class Subject:
    # ინახავს საგნის საერთო მონაცემებს, რომლებიც მის ყველა ჯგუფზე ვრცელდება
    def __init__(
        self,
        subject_id,
        name,
        hours_per_week,
        required_room_type="Lecture Hall",
    ):
        self._subject_id = subject_id
        self._name = name
        self._hours_per_week = hours_per_week
        self._required_room_type = required_room_type

    @property
    def subject_id(self):
        return self._subject_id

    @property
    def name(self):
        return self._name

    @property
    def hours_per_week(self):
        return self._hours_per_week

    @property
    def required_room_type(self):
        return self._required_room_type
