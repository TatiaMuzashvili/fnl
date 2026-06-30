# განრიგის ერთი ჩანაწერის მონაცემთა მოდელი
class TimetableEntry:
    # ინახავს საგნის ჯგუფს, ოთახს, დღესა და დროს
    def __init__(
        self,
        entry_id,
        subject_group_id,
        room_id,
        day,
        start_time,
        end_time,
    ):
        self._entry_id = entry_id
        self._subject_group_id = subject_group_id
        self._room_id = room_id
        self._day = day
        self._start_time = start_time
        self._end_time = end_time

    @property
    def entry_id(self):
        return self._entry_id

    @property
    def subject_group_id(self):
        return self._subject_group_id

    @property
    def room_id(self):
        return self._room_id

    @property
    def day(self):
        return self._day

    @property
    def start_time(self):
        return self._start_time

    @property
    def end_time(self):
        return self._end_time
